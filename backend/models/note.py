import re

from config import MEDIA_DIR

from . import db
from .publication import Publication
from .record import Record
from .setting import Setting
from .work import Work


def plain(title):
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"<[^>]+>|&[a-z]+;", "", title.lower()))


class LectureNote(Work, Record):
    """A PDF card on Notes of Theoretical Physics."""

    __tablename__ = "lecture_note"
    title = db.Column(db.String(300), nullable=False)
    pdf = db.Column(db.String(300), nullable=False)
    preview = db.Column(db.String(120))
    authors = db.Column(db.String(300))
    date = db.Column(db.String(10))
    topics = db.Column(db.Text)
    FIELDS = {k: k for k in ("title", "pdf", "preview", "authors", "date", "topics", "kind", "affiliations")}

    @property
    def paper(self):
        """The publication this is the PDF of, if it is one."""
        return next((p for p in Publication.query if plain(self.title) in (plain(p.title), plain(p.listing_title or ""))), None)

    @property
    def author_line(self):
        return ", ".join(name.strip() for name in (self.authors or Setting.get("title")).split(";"))

    @property
    def label(self):
        return self.kind or (self.paper.label if self.paper else "Notes")

    @property
    def images(self):
        """The cover and the pages of its card."""
        folder = "images/pdf-previews"
        names = ["cover", "page-2", "page-3", "page-4"] if self.preview else []
        found = [f"{folder}/{self.preview}-{name}.jpg" for name in names if (MEDIA_DIR / folder / f"{self.preview}-{name}.jpg").exists()]
        return [{"id": None, "src": src, "large": src, "label": None, "caption": ""} for src in found]
