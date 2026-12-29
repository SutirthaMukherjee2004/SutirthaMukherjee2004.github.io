from . import db
from .record import Record
from .work import Pictured, Work, WorkFigure


class Talk(Work, Pictured, Record):
    """A talk or poster. Its slides, and the plots on them, are taken out of the PDF by extra_utils/talks.py."""

    __tablename__ = "talk"
    slug = db.Column(db.String(80), unique=True, nullable=False)
    title = db.Column(db.Text, nullable=False)
    authors = db.Column(db.Text)
    event = db.Column(db.Text)
    date = db.Column(db.String(60))
    link = db.Column(db.String(300))
    pdf = db.Column(db.String(300))  # only for the owner; visitors see the slides
    abstract = db.Column(db.Text)
    project = db.Column(db.String(60))
    figures = db.relationship("TalkFigure", backref="talk", order_by="TalkFigure.position", cascade="all, delete-orphan")
    FIELDS = {"id": "slug", **{k: k for k in ("title", "kind", "authors", "affiliations", "event", "date", "link", "pdf",
                                              "abstract", "project")}}

    @property
    def label(self):
        return self.kind or "Presentation/Talk"

    @property
    def slides(self):
        return [image for image, figure in zip(self.images, self.figures) if figure.label]

    @property
    def plots(self):
        """The pictures on the slides; they have no number of their own."""
        return [image for image, figure in zip(self.images, self.figures) if not figure.label]


class TalkFigure(WorkFigure, Record):
    __tablename__ = "talk_figure"
    talk_id = db.Column(db.Integer, db.ForeignKey("talk.id"), nullable=False)
    FIELDS = {"src": "src", "label": "label", "caption": "caption"}
