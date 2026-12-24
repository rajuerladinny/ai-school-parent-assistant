"""Validate the entire CSV before linking any class registrations."""
import csv
import io
import re

from fastapi import HTTPException
from . import children
from .circulars import Membership


def parse(content):
    try:
        delimiter = "\t" if "\t" in content.partition("\n")[0] else ","
        reader = csv.DictReader(io.StringIO(content.lstrip('\ufeff')), strict=True, delimiter=delimiter)
        if reader.fieldnames != ['username','section','student','student_code']:
            raise ValueError()
        seen, names, rows = set(), set(), []
        for row in reader:
            if None in row or len(rows)>=200:
                raise ValueError()
            item = Membership(**row)
            item.username = item.username.lower()
            item.student_code = item.student_code.upper()
            key = (item.username,item.student_code)
            name = (item.username,item.section,item.student.casefold())
            if (key in seen or name in names or not item.student or item.student[0] in '=+-@'
                    or not re.fullmatch(r'[a-z0-9_.][a-z0-9_.-]{2,79}',item.username)):
                raise ValueError()
            seen.add(key)
            names.add(name)
            rows.append(item)
        if not rows:
            raise ValueError()
        return rows
    except (ValueError, TypeError, csv.Error):
        raise HTTPException(422, "Check CSV headers, missing fields, duplicates and 200-row limit.") from None


def link(c,school,content,apply):
    rows = parse(content)
    for item in rows:
        parent = c.execute("SELECT id FROM parent_accounts WHERE school_id=? AND username=? AND enabled",
                           (school,item.username)).fetchone()
        if not parent or c.execute("""SELECT 1 FROM family_children WHERE school=? AND parent=?
                 AND (student_code=? OR (section=? AND student=?))""",
                 (school,parent[0],item.student_code,item.section,item.student)).fetchone():
            raise HTTPException(409, "Parent missing or link already exists. No changes saved.")
        if apply:
            args = (school,parent[0],item.section)
            c.execute("INSERT INTO circular_groups VALUES(?,?,?) ON CONFLICT DO NOTHING",args)
            children.link(c,args,item.student,item.student_code)
    return {"count":len(rows),"applied":apply}


def enrol(c, school, content, apply):
    """A separate new-family flow prevents linking to a mistyped existing account."""
    import hashlib
    import secrets

    rows = parse(content)
    names = sorted({item.username for item in rows})
    collision = HTTPException(409, "Username already exists. Use the existing-family import for links.")
    for name in names:
        if c.execute("SELECT id FROM parent_accounts WHERE school_id=? AND username=?",
                     (school, name)).fetchone():
            raise collision
    result = {"count": len(rows), "families": names, "applied": apply}
    if not apply:
        return result
    codes = {}
    for name in names:
        code = secrets.token_urlsafe(32)
        digest = hashlib.sha256(code.encode()).hexdigest()
        if not c.execute("SELECT pilot.enrol(?,?,?)", (school, name, digest)).fetchone()[0]:
            raise collision
        codes[name] = code
    link(c, school, content, True)
    return dict(result, invitations=codes)
