from config import PRIVATE_DIR
from extra_utils import media
from models import Artwork, ContentBlock, GalleryItem, GraphLink, GraphNode, db

from .base import Field, Section
from .research import PICTURES_NOTE, join_pictures


def _suggest(key):
    return lambda: sorted({str((n.details or {}).get(key)) for n in GraphNode.query if (n.details or {}).get(key)})


class Courses(Section):
    key = "courses"
    quick_add = True
    title = "Courses & journey"
    singular = "Course"
    icon = "bi-diagram-3"
    description = "The nodes of the graph on Academics. A course is connected by itself: to its semester " \
                  "(IISER, TIFR) or to its level (IIT Madras)."
    model = GraphNode
    pages = ["teaching.html"]
    scope = "graph"
    scope_label = "Graph"
    columns = ["id", "name", "type", "semester", "level", "credits"]
    fields = [
        Field("id", "Code", required=True, help="Unique, for example PHY101."),
        Field("name", "Name", required=True),
        Field("fullName", "Full name"),
        Field("type", "Type", required=True, options=lambda: sorted({n.type for n in GraphNode.query})),
        Field("size", "Dot size", "number"),
        Field("semester", "Semester", help="A number for IISER (3), or a node such as tifr_sem1.",
              options=_suggest("semester")),
        Field("level", "Level", options=_suggest("level")),
        Field("credits", "Credits", "number"),
        Field("code", "Course code"),
        Field("program", "Programme"),
        Field("track", "Track"),
        Field("electiveGroup", "Elective group"),
        Field("prerequisite", "Prerequisite"),
        Field("corequisite", "Corequisite"),
        Field("status", "Status"),
        Field("codes", "Codes"),
        Field("description", "Description", "textarea"),
        Field("note", "Note", "textarea"),
        Field("warning", "Warning", "textarea"),
        Field("x", "x in the small graph", "number", help="Home page graph only."),
        Field("y", "y in the small graph", "number", help="Home page graph only."),
    ]

    def scopes(self):
        return [("iiser", "IISER Mohali"), ("iitm", "IIT Madras"), ("tifr", "TIFR"),
                ("institutes", "Institutes"), ("summary", "Small graph on the home page")]

    def clean(self, raw, partial=False):
        if isinstance(raw.get("semester"), int):
            raw = {**raw, "semester": str(raw["semester"])}
        values = super().clean(raw, partial)
        if (values.get("semester") or "").isdigit():
            values["semester"] = int(values["semester"])
        return values

    def merged(self, row, other):
        values, lost = super().merged(row, other)
        return values, [(name, value) for name, value in lost if name not in ("Code", "Dot size", "x in the small graph", "y in the small graph")]

    def before_merge(self, row, other):
        """The lines of the graph that ended at the other course end here now."""
        places = {"summary": ["summary"], "institutes": ["structure", "prerequisites"]}.get(row.graph, ["structure", "prerequisites"])
        links = [link for link in GraphLink.query if link.graph in places]
        known = {(link.graph, link.source, link.target) for link in links if other.node_id not in (link.source, link.target)}
        for link in links:
            if other.node_id in (link.source, link.target):
                ends = [row.node_id if end == other.node_id else end for end in (link.source, link.target)]
                if ends[0] == ends[1] or (link.graph, *ends) in known:
                    db.session.delete(link)
                else:
                    link.source, link.target = ends
                    known.add((link.graph, *ends))
        for node in GraphNode.query.filter_by(graph=row.graph):  # the courses of a semester or level
            for key in ("semester", "level"):
                if (node.details or {}).get(key) == other.node_id:
                    node.update({key: row.node_id})


class Movies(Section):
    """Cards with a movie, a sketch or a picture. Merged ones share a card, on which one leafs through them."""

    merge_note = "Both stay: one card shows them one after the other. With \"Take apart\" in its form they get their own cards again."

    def merged(self, row, other):
        return {}, []

    def joined(self, row, other):
        pieces = [{k: v for k, v in piece.to_dict().items() if k != "more"} | ({} if piece.kind == row.kind else {"kind": piece.kind})
                  for piece in other.pieces]
        return {"more": [*(row.more or []), *pieces]}

    def split(self, row):
        rows = self.rows(kind=row.kind)
        new = [GalleryItem(kind=piece.kind, **{k: v for k, v in piece.to_dict().items() if k != "more"}) for piece in row.pieces[1:]]
        for item in new:
            item.group = row.group  # below the heading the card has now
        row.more = None
        at = rows.index(row) + 1
        for position, item in enumerate([*rows[:at], *new, *rows[at:]]):
            item.position = position
        db.session.add_all(new)


class GalleryItems(Movies):
    key = "gallery-items"
    quick_add = True
    title = "Movies & sketches"
    singular = "Movie or picture"
    icon = "bi-film"
    description = "The Processing & p5.js gallery on the Movies page."
    model = GalleryItem
    pages = ["teaching/movies/index.html"]
    scope = "kind"
    scope_label = "Kind"
    columns = ["title", "src"]
    fields = [
        Field("src", "File", "file", required=True, store=media.movie_item, base="teaching/movies",
              help="A picture, or a movie of any size: it is compressed for the web and gets a poster."),
        Field("title", "Title", help="Needed for animations; pictures are named after their file."),
        Field("credit", "Made by", help="A note for yourself, when it is not your own. It is not shown on the website."),
        Field("library", "Made with", help="The library or program, such as p5.js, OpenGL or Matplotlib."),
        Field("code", "Code", help="Optional: the address of the program, such as a page on GitHub."),
        Field("group", "Heading", help="For an animation: the heading it stands under.",
              options=lambda: [name for name, _ in GalleryItem.groups()]),
        Field("thumb", "Thumbnail", "file", store=media.movie_thumb, base="teaching/movies",
              help="Made for you; upload one here to replace it."),
        Field("sketch", "p5.js sketch", "file", store=media.sketch, base="teaching",
              help="Optional, for a picture: the sketch.js file. A click on the card then runs it."),
        Field("loop", "Loop", "file", store=media.movie_loop, base="teaching/movies",
              help="The small copy that plays by itself. Made for you from a movie; for a sketch you can upload "
                   "a screen recording."),
    ]

    def scopes(self):
        return [("image", "p5.js sketches and pictures"), ("animation", "Animations and movies")]

    def rows(self, **filters):
        return [row for row in super().rows(**filters) if row.kind != "private"]


class Artworks(Section):
    key = "artworks"
    quick_add = True
    title = "Arts / Gallery"
    singular = "Artwork"
    icon = "bi-palette"
    model = Artwork
    pages = ["arts.html"]
    newest_first = True
    columns = ["title", "src"]
    fields = [
        Field("title", "Title", required=True),
        Field("src", "Picture", "file", required=True, store=media.artwork,
              help="Both sizes are made for you."),
        Field("full", "Full-size picture", "file", store=media.artwork,
              help="Filled in by the upload above; opens on click."),
        Field("alt", "Description for screen readers"),
    ]

    def apply(self, row, values):
        if "title" in values:
            row.title = values["title"]
        super().apply(row, values)

    def before_delete(self, row):
        block = ContentBlock.get("arts", row.block)
        if block:
            db.session.delete(block)

    merge_note = f"{PICTURES_NOTE} The title is that of the first one."

    def merged(self, row, other):
        return {}, [("Title", other.title)] if other.title != row.title else []

    def joined(self, row, other):
        image, _ = join_pictures(row.full or row.src, None, other.full or other.src, None)
        return {**media.merged_artwork(image), "alt": "; ".join(filter(None, (row.alt, other.alt))) or None}



class PrivateMovies(Movies):
    key = "private-movies"
    quick_add = True
    title = "Private page"
    singular = "Private movie"
    icon = "bi-lock-fill"
    description = "Movies only you can see. On the live website they are encrypted and open with your password."
    model = GalleryItem
    pages = ["private.html"]
    private = True
    columns = ["title", "src"]
    fields = [
        Field("src", "File", "file", required=True, store=media.private_movie, folder=PRIVATE_DIR),
        Field("title", "Title", required=True),
        Field("credit", "Made by", help="A note for yourself, when it is not your own. It is not shown on the website."),
        Field("library", "Made with", help="The library or program, such as p5.js, OpenGL or Matplotlib."),
        Field("code", "Code", help="Optional: the address of the program, such as a page on GitHub."),
        Field("thumb", "Thumbnail", help="Made for you."),
        Field("loop", "Loop", help="Made for you: the small copy that plays by itself."),
    ]

    def rows(self, **filters):
        return super().rows(kind="private")

    def before_create(self, row, values):
        row.kind = "private"


ACADEMICS = [Courses(), GalleryItems(), Artworks(), PrivateMovies()]
