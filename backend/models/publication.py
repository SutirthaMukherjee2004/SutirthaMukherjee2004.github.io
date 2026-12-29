import re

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
    def dois(self):
        """(DOI, who gave it) pairs for the badges. Every paper on arXiv has one of arXiv by itself."""
        given = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", (self.doi or "").strip(), flags=re.I)
        found = [(given, "zenodo" if "zenodo" in given.lower() else "journal")] if given.startswith("10.") else []
        if self.arxiv and "arxiv" not in given.lower():
            found.append((f"10.48550/arXiv.{re.sub(r'v[0-9]+$', '', self.arxiv)}", "arxiv"))
        return [(doi, "arxiv" if "10.48550/arxiv" in doi.lower() else giver) for doi, giver in found]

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
