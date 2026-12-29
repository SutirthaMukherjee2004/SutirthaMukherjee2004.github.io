from flask import Blueprint

from models import LABELS, GalleryItem, LectureNote, Publication, Talk, Topic

from .utils import render_page

academics = Blueprint("academics", __name__)


@academics.route("/teaching.html")
def overview():
    return render_page("teaching.html")


@academics.route("/teaching/lecture_canary.html")
def lecture_notes():
    return render_page("teaching/lecture_canary.html", notes=LectureNote.ordered())


@academics.route("/teaching/works.html")
def works():
    """Everything there is, each with its label. A note that is the PDF of a listed paper is not shown a second time."""
    talks, papers = Talk.ordered(), Publication.ordered()
    projects = [topic for topic in Topic.ordered() if topic.images()]
    notes = [note for note in LectureNote.ordered() if not note.paper]
    found = [work.label for work in talks + papers + projects + notes]
    labels = [(label, found.count(label)) for label in LABELS if label in found]
    return render_page("teaching/works.html", talks=talks, papers=papers, projects=projects, notes=notes, labels=labels,
                       count=len(found))


@academics.route("/teaching/<slug>.html")
def subject(slug):
    return render_page(f"teaching/{slug}.html")


@academics.route("/teaching/movies/")
@academics.route("/teaching/movies/index.html")
def movies():
    return render_page("teaching/movies/index.html", images=GalleryItem.ordered(kind="image"),
                       groups=GalleryItem.groups())
