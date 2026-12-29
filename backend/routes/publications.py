from flask import Blueprint

from extra_utils.stats import publication_stats
from models import Publication

from .utils import render_page

publications = Blueprint("publications", __name__)


@publications.route("/publications.html")
def overview():
    pubs = Publication.ordered()
    return render_page("publications.html", publications=pubs, stats=publication_stats(pubs))
