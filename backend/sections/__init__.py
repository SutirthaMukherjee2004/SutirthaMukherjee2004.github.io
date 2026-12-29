"""What can be edited: every content type, declared once.

The admin pages, the REST API and the CSV exports are all generated from this list.
To make something new editable, add a model and one Section here.
"""
from flask import g

from models import Setting

from .academics import ACADEMICS
from .base import Section, ValidationError
from .home import HOME
from .research import RESEARCH
from .site import SITE

GROUPS = [("Research", RESEARCH), ("Home page", HOME), ("Academics & media", ACADEMICS), ("Website", SITE)]
SECTIONS = {section.key: section for _, group in GROUPS for section in group}


def taken_apart(key, row_id):
    """The address that takes a merged row apart again, or None. Asked for every row, so it looks only once."""
    if "taken_apart" not in g:
        g.taken_apart = {}
        for entry in Setting.undo_list():
            if entry["kind"] != "merge" or not entry["on"]:
                continue
            section, column, value = entry["on"].split("|", 2)
            row = SECTIONS[section].model.query.filter_by(**{column: value}).first() if section in SECTIONS else None
            if row:
                g.taken_apart.setdefault((section, row.id), f"/admin/undo/{entry['id']}")
    return g.taken_apart.get((key, row_id))
