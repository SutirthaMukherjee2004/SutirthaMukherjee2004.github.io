"""What can be edited: every content type, declared once.

The admin pages, the REST API and the CSV exports are all generated from this list.
To make something new editable, add a model and one Section here.
"""
from .academics import ACADEMICS
from .base import Section, ValidationError
from .home import HOME
from .research import RESEARCH
from .site import SITE

GROUPS = [("Research", RESEARCH), ("Home page", HOME), ("Academics & media", ACADEMICS), ("Website", SITE)]
SECTIONS = {section.key: section for _, group in GROUPS for section in group}
