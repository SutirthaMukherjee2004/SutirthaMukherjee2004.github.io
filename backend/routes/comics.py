from flask import Blueprint

from .utils import render_page

comics = Blueprint("comics", __name__)


@comics.route("/comics.html")
def overview():
    return render_page("comics.html")


@comics.route("/comics/<slug>.html")
def comic(slug):
    return render_page(f"comics/{slug}.html")
