from . import db
from .record import Record


class Experience(Record):
    __tablename__ = "experience"
    highlight = db.Column(db.String(40))
    title = db.Column(db.String(200), nullable=False)
    organisation = db.Column(db.String(200), nullable=False)
    duration = db.Column(db.String(120))
    description = db.Column(db.Text)
    logo = db.Column(db.String(200))
    logo_alt = db.Column(db.String(120))
    logo_size = db.Column(db.String(10))
    href = db.Column(db.String(200))
    translation = db.Column(db.String(60))
    FIELDS = {k: k for k in ("highlight", "title", "organisation", "duration", "description", "logo", "logo_alt",
                             "logo_size", "href", "translation")}
