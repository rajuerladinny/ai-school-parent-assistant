"""Validate the entire CSV before linking any class registrations."""
import csv
import io
import re

from fastapi import HTTPException
from . import children
from .circulars import Membership


def parse(content):
    try:
        reader = csv.DictReader(io.StringIO(content.lstrip('\ufeff')), strict=True)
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
