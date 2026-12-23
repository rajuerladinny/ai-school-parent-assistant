"""Operator-only onboarding. No owner DSN or invitation codes go to the web server."""
import argparse
import hashlib
import json
import os
import re
import secrets
from pathlib import Path

from app import children
from app.postgres_adapter import connect
from app.pilot_roster import parse


def issue(c, school, kind, account):
    code = secrets.token_urlsafe(32)
    c.execute("""INSERT INTO pilot.invites(digest,school,kind,account) VALUES(?,?,?,?)
                 ON CONFLICT(school,kind,account) DO UPDATE
                 SET digest=excluded.digest,expires=excluded.expires""",
              (hashlib.sha256(code.encode()).hexdigest(), school, kind, account))
    return code


def onboard(c, slug, name, director, teacher, roster):
    rows = parse(roster)
    if not re.fullmatch('[a-z0-9-]{3,40}',slug) or not name.strip():
        raise ValueError("Invalid school")
    if not all(re.fullmatch('[a-z0-9_.-]{3,80}',u) for u in (director,teacher)):
        raise ValueError("Invalid staff username")
    school = c.execute("INSERT INTO schools(slug,name) VALUES(?,?) RETURNING id",(slug,name)).fetchone()[0]
    codes = {}
    for username, role in [(director,'school_admin'),(teacher,'staff')]:
        staff = c.execute("""INSERT INTO staff_accounts(school_id,username,display_name,salt,password_hash,role)
                VALUES(?,?,?,?,'locked',?) RETURNING id""",
                (school,username,username,secrets.token_hex(16),role)).fetchone()[0]
        codes['staff/'+username] = issue(c,school,'staff',staff)
    parents = {}
    for row in rows:
        if row.username not in parents:
            parent = c.execute("""INSERT INTO parent_accounts(school_id,username,display_name,salt,password_hash)
                     VALUES(?,?,?,?,'locked') RETURNING id""",
                     (school,row.username,row.username,secrets.token_hex(16))).fetchone()[0]
            parents[row.username] = parent
            codes['parent/'+row.username] = issue(c,school,'parent',parent)
        args = (school,parents[row.username],row.section)
        c.execute("INSERT INTO circular_groups VALUES(?,?,?) ON CONFLICT DO NOTHING",args)
        children.link(c,args,row.student,row.student_code)
    # Initially assign only the first class, never every class in a mixed roster.
    c.execute("INSERT INTO pilot.assignments VALUES(?,?,?)",(school,staff,rows[0].section))
    return codes


def operator():
    parser = argparse.ArgumentParser()
    parser.add_argument("slug")
    parser.add_argument("output",type=Path)
    parser.add_argument("--recover", help="Verified account, parent/username or staff/username")
    parser.add_argument("--csv",type=Path)
    parser.add_argument("--name")
    parser.add_argument("--director")
    parser.add_argument("--teacher")
    args = parser.parse_args()
    if not args.recover and not all((args.name,args.csv,args.director,args.teacher)):
        parser.error("Supply name, director, teacher and CSV")
    with connect(os.environ['PILOT_OWNER_DSN']) as c:
        if args.recover:
            kind,username = args.recover.split('/',1)
            table = {'staff':'staff_accounts','parent':'parent_accounts'}[kind]
            row = c.execute(f"""SELECT a.school_id,a.id FROM {table} a JOIN schools s ON s.id=a.school_id
                                WHERE s.slug=? AND a.username=? AND a.enabled AND s.active""",
                            (args.slug,username)).fetchone()
            if not row:
                raise ValueError('No active account')
            codes = {args.recover:issue(c,row[0],kind,row[1])}
        else:
            codes = onboard(c,args.slug,args.name,args.director,args.teacher,args.csv.read_text(encoding="utf-8-sig"))
        with os.fdopen(os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:
            json.dump(codes,f)


if __name__ == '__main__':
    operator()
