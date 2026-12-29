from . import db
from .record import Record


class Education(Record):
    __tablename__ = "education"
    degree = db.Column(db.String(160), nullable=False)
    institute = db.Column(db.String(160), nullable=False)
    FIELDS = {"degree": "degree", "institute": "institute"}


class Interest(Record):
    __tablename__ = "interest"
    text = db.Column(db.String(200), nullable=False)
    FIELDS = {"text": "text"}


class SocialLink(Record):
    __tablename__ = "social_link"
    title = db.Column(db.String(60), nullable=False)
    href = db.Column(db.String(300), nullable=False)
    icon = db.Column(db.Text, nullable=False)
    external = db.Column(db.Boolean, default=True)
    FIELDS = {k: k for k in ("title", "href", "icon", "external")}


class FeatureCard(Record):
    """The nine doodle tiles on the home page."""

    __tablename__ = "feature_card"
    title = db.Column(db.String(60), nullable=False)
    href = db.Column(db.String(120), nullable=False)
    image = db.Column(db.String(200), nullable=False)
    FIELDS = {"title": "title", "href": "href", "image": "image"}
