from flask import Blueprint

from models import Topic

from .utils import render_page

research = Blueprint("research", __name__)


@research.route("/research.html")
def overview():
    return render_page("research.html", topics=Topic.ordered())


@research.route("/research/<slug>.html")
def topic(slug):
    topics = Topic.ordered()
    return render_page(f"research/{slug}.html", topics=topics,
                       topic=next((t for t in topics if t.page == f"{slug}.html"), None))
