"""What every piece of work has: a label, authors with their institutes, and pictures."""
from . import db

LABELS = ["Paper", "Preprint", "Project", "Thesis", "Presentation/Talk", "Poster", "Notes"]


def institutes(text):
    """(names, institute) pairs of lines such as "S. Mukherjee, S. Majumdar | TIFR, Mumbai". A line without names is
    an institute of everybody."""
    lines = [line.rpartition("|") for line in (text or "").splitlines() if line.strip()]
    return [(names.strip(), institute.strip()) for names, _, institute in lines]


class Work:
    kind = db.Column(db.String(30))  # one of LABELS; empty: worked out, see `label`
    affiliations = db.Column(db.Text)  # one line per institute: "S. Mukherjee, S. Majumdar | TIFR, Mumbai"

    @property
    def label(self):
        return self.kind or "Paper"

    @property
    def institutes(self):
        return institutes(self.affiliations)


class Pictured:
    """A work with figures, each stored as <folder>/<name>.webp with a small copy in <folder>/thumb/."""

    @property
    def paragraphs(self):
        return [p for p in (self.abstract or "").split("\n\n") if p.strip()]

    @property
    def images(self):
        """The figures as templates/partials/_figures.html wants them."""
        return [{"id": f.id, "src": f.preview, "large": f.src, "label": f.label, "caption": f.caption}
                for f in self.figures]

    def to_dict(self):
        data = super().to_dict()
        return {**data, "figures": [f.to_dict() for f in self.figures]} if self.figures else data


class WorkFigure:
    src = db.Column(db.String(200), nullable=False)
    label = db.Column(db.String(20))
    caption = db.Column(db.Text)

    @property
    def preview(self):
        """The small version, papers/<paper>/thumb/<figure>.webp."""
        folder, name = self.src.rsplit("/", 1)
        return f"{folder}/thumb/{name}"
