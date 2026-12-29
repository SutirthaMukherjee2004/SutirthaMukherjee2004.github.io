from . import db
from .record import Record
from .work import Pictured, Work, WorkFigure


class Publication(Work, Pictured, Record):
    __tablename__ = "publication"
    slug = db.Column(db.String(80), unique=True, nullable=False)
    title = db.Column(db.Text, nullable=False)
    listing_title = db.Column(db.Text)
    authors = db.Column(db.Text, nullable=False)
    year = db.Column(db.String(4), nullable=False)
    venue = db.Column(db.Text, default="")
    cite = db.Column(db.String(300), default="")
    doi = db.Column(db.String(300), default="")
    ads = db.Column(db.String(300), default="")
    pdf = db.Column(db.String(300), default="")
    citations = db.Column(db.Integer, default=0)
    arxiv = db.Column(db.String(40))
    project = db.Column(db.String(60))  # the research project (its slug) whose page shows the figures too
    abstract = db.Column(db.Text)  # plain text, formulas between dollar signs
    figures = db.relationship("PublicationFigure", backref="publication", order_by="PublicationFigure.position",
                              cascade="all, delete-orphan")
    FIELDS = {"id": "slug", **{k: k for k in ("authors", "year", "title", "venue", "cite", "doi", "ads", "pdf",
                                              "citations", "listing_title", "arxiv", "project",
                                              "abstract", "kind", "affiliations")}}

    @property
    def label(self):
        """Until a paper has a journal or a conference, it is a preprint."""
        return self.kind or ("Preprint" if not self.venue or self.venue.startswith("arXiv") else "Paper")

    @property
    def link(self):
        """Where the title leads: INSPIRE, else arXiv, else the PDF."""
        return self.ads or (f"https://arxiv.org/abs/{self.arxiv}" if self.arxiv else self.pdf)


class PublicationFigure(WorkFigure, Record):
    """A figure of a paper, usually taken out of its PDF by extra_utils/arxiv.py."""

    __tablename__ = "publication_figure"
    publication_id = db.Column(db.Integer, db.ForeignKey("publication.id"), nullable=False)
    twin = db.Column(db.String(200))  # the figure of the project that is the same picture
    FIELDS = {"src": "src", "label": "label", "caption": "caption", "twin": "twin"}
