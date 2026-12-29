import re
from pathlib import Path

from config import MEDIA_DIR

from . import db
from .page import ContentBlock
from .record import Record


class GalleryItem(Record):
    """Media on the Movies page: a picture or p5.js sketch, or an animation; or a movie of the private page."""

    __tablename__ = "gallery_item"
    KINDS = ["image", "animation", "private"]

    kind = db.Column(db.String(10), nullable=False)
    src = db.Column(db.String(300), nullable=False)
    title = db.Column(db.String(160))
    thumb = db.Column(db.String(200))
    credit = db.Column(db.String(160))  # who made a movie that is not the owner's
    library = db.Column(db.String(160))  # what it was made with: p5.js, OpenGL, Matplotlib ...
    code = db.Column(db.String(300))    # where the program can be read
    group = db.Column(db.String(80))    # the heading an animation stands under
    loop = db.Column(db.String(200))    # the small silent copy that plays by itself
    sketch = db.Column(db.String(200))  # the page a p5.js sketch runs in, relative to teaching/
    more = db.Column(db.JSON(none_as_null=True))      # the movies that were merged into this card, as in data/
    FIELDS = {k: k for k in ("src", "title", "credit", "library", "code", "group", "thumb", "loop", "sketch",
                                "more")}
    FOLDER = MEDIA_DIR / "teaching/movies"

    @staticmethod
    def groups():
        """(heading, movies) pairs, in the order in which the headings first appear."""
        found = {}
        for item in GalleryItem.ordered(kind="animation"):
            found.setdefault(item.group or "Animations and Movies", []).append(item)
        return list(found.items())

    @staticmethod
    def merge_groups(number, other):
        """The movies below the second heading follow those below the first one."""
        groups = GalleryItem.groups()
        name, _ = groups[number]
        for item in groups[other][1]:
            item.group = name
        rows = [item for i, (_, items) in enumerate(groups) if i != other
                for item in (items + groups[other][1] if i == number else items)]
        for position, item in enumerate(rows):
            item.position = position

    @property
    def pieces(self):
        """This card and the ones that were merged into it."""
        return [self, *(GalleryItem(kind=piece.get("kind", self.kind), **{k: v for k, v in piece.items() if k in self.FIELDS})
                        for piece in self.more or [])]

    @property
    def files(self):
        return [name for name in (self.src, self.thumb, self.loop) if name]

    @property
    def name(self):
        return self.title or re.sub(r"[\s_-]+", " ", Path(self.src).stem).strip()

    @property
    def preview(self):
        """The small picture: the chosen one, the one made on upload, or the picture itself."""
        if self.thumb or self.kind != "image":
            return self.thumb
        slug = re.sub(r"[^a-z0-9]+", "-", Path(self.src).stem.lower()).strip("-")
        small = f"thumbs/images/{slug}.webp"
        return small if (self.FOLDER / small).exists() else self.src


class Artwork(Record):
    """A picture on Arts/Gallery. Its title is a content block, so #edit can change it too."""

    __tablename__ = "artwork"
    src = db.Column(db.String(300), nullable=False)
    full = db.Column(db.String(300))
    alt = db.Column(db.String(300))
    block = db.Column(db.String(60), unique=True, nullable=False)
    FIELDS = {"src": "src", "full": "full", "alt": "alt", "block": "block"}

    @property
    def title(self):
        block = ContentBlock.get("arts", self.block) if self.block else None
        return block.html if block else ""

    @title.setter
    def title(self, html):
        if not self.block:
            used = [int(a.block.split("-")[1]) for a in Artwork.query.all()]
            self.block = f"art-{max(used, default=0) + 2}"
            db.session.add(ContentBlock(page_key="arts", block_key=self.block, html=html,
                                        position=ContentBlock.next_position(page_key="arts")))
        else:
            ContentBlock.get("arts", self.block).html = html

    def to_public(self):
        return {**super().to_public(), "title": self.title}
