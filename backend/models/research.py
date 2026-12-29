import posixpath
import re

from extra_utils.captions import figure_caption

from . import db
from .page import ContentBlock, Page
from .publication import Publication
from .record import Record
from .talk import Talk
from .work import institutes


def preview(src):
    """The small version of a figure, where there is one."""
    return src.replace("paper-figures-web/", "paper-figures-thumb/")


class Topic(Record):
    """A research project, shown on Research and in the Key Projects panel."""

    __tablename__ = "topic"
    slug = db.Column(db.String(60), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    page = db.Column(db.String(80), nullable=False)
    thumb = db.Column(db.String(200))
    blurb = db.Column(db.Text)
    category = db.Column(db.String(30), nullable=False)
    summary = db.Column(db.Text, default="")
    auto_captions = db.Column(db.Boolean)
    collaborators = db.Column(db.Text)  # one line each: "A. Srivastav | IIT Bombay"
    relevant = db.Column(db.Text)  # papers of others, one line each: "authors (year) | title | journal | link"
    diagram = db.Column(db.String(200))  # a drawing that stands beside its explanation
    diagram_caption = db.Column(db.Text)
    diagram_text = db.Column(db.Text)
    figures = db.relationship("Figure", backref="topic", order_by="Figure.position", cascade="all, delete-orphan")

    CATEGORIES = ["Mini-Projects", "Major-Projects", "Thesis"]
    FIELDS = {"id": "slug", **{k: k for k in ("title", "page", "thumb", "blurb", "category", "summary",
                                              "auto_captions", "collaborators", "relevant", "diagram",
                                              "diagram_caption", "diagram_text")}}

    def to_dict(self):
        return {**super().to_dict(), "plots": [f.to_dict() for f in self.figures]}

    def to_public(self):
        """What the website needs: every figure carries its caption."""
        data = self.to_dict()
        if data.pop("auto_captions", False):
            for plot, figure in zip(data["plots"], self.figures):
                plot["caption"] = self.caption(figure)
            if self.thumb:
                data["previewPlots"] = [{"src": self.thumb, "caption": self.title}]
        return data

    # What the templates show. All addresses are relative to research/.

    def caption(self, figure):
        return figure.caption or self._twins().get(figure.src) or (
            figure_caption(self.title, figure.src) if self.auto_captions else "")

    label = "Project"

    @property
    def talks(self):
        return Talk.ordered(project=self.slug)

    @property
    def papers(self):
        """The papers that belong to the project."""
        return Publication.ordered(project=self.slug)

    @property
    def people(self):
        """(names, institute) of everybody it is done with."""
        return institutes(self.collaborators)

    @property
    def relevant_papers(self):
        found = []
        for line in filter(str.strip, (self.relevant or "").splitlines()):
            authors, title, place, link = ([part.strip() for part in line.split("|")] + [""] * 3)[:4]
            if re.fullmatch(r"\d{4}\.\d{4,5}|[a-z-]+/\d{7}", link):
                link = f"https://arxiv.org/abs/{link}"
            elif link.startswith("10."):
                link = f"https://doi.org/{link}"
            found.append({"authors": authors, "title": title, "place": place,
                          "link": link if re.match("https?://", link) else ""})
        return found

    @property
    def drawing(self):
        """The diagram as templates/partials/_figures.html wants it."""
        return self.diagram and {"src": self.diagram, "large": self.diagram, "full": self.diagram,
                                 "caption": self.diagram_caption or self.title}

    def paper_plots(self, paper):
        """The figures of one of its papers, without those the project shows already."""
        return [{**image, **{k: f"../{image[k]}" for k in ("src", "large")}, "full": f"../{image['large']}"}
                for image, figure in zip(paper.images, paper.figures) if not figure.twin]

    def _twins(self):
        return {f.twin: f.caption for paper in self.papers for f in paper.figures if f.twin}

    def images(self):
        """Every picture of the project, for the home page and its collage on Research."""
        images = {}
        of_papers = [image for paper in self.papers for image in self.paper_plots(paper)]
        for image in ([self.drawing] if self.diagram else []) + self.plots() + of_papers + [{"src": preview(src), "large": src, "full": src, "caption": ""}
                                     for src in [self.thumb, *self._images_in_text()] if src]:
            full = posixpath.normpath(image["full"])
            images.setdefault(full, {**image, "full": full, "caption": image["caption"] or self.title})
        return list(images.values())

    def plots(self):
        """The figures of the project's own page."""
        return [{"id": f.id, "src": preview(f.src), "large": f.src, "full": f.full or f.src, "caption": self.caption(f)}
                for f in self.figures]

    def _images_in_text(self):
        page = Page.get(f"research/{self.page}")
        body = ContentBlock.get(page.content, "body") if page and page.content else None
        sources = re.findall(r'<img\b[^>]*?\bsrc="([^"]+)"', body.html) if body else []
        return [s for s in sources if not re.search("profile|logo|favicon", s, re.I)]


class Figure(Record):
    __tablename__ = "figure"
    topic_id = db.Column(db.Integer, db.ForeignKey("topic.id"), nullable=False)
    src = db.Column(db.String(200), nullable=False)
    full = db.Column(db.String(200))
    caption = db.Column(db.Text)
    FIELDS = {"src": "src", "full": "full", "caption": "caption"}

    @property
    def preview(self):
        return preview(self.src)
