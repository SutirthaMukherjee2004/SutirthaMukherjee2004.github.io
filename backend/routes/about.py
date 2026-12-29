from flask import Blueprint

from models import Artwork, NewsItem

from .utils import render_page

about = Blueprint("about", __name__)


@about.route("/vita.html")
def vita():
    return render_page("vita.html")


@about.route("/whatsnew.html")
def whatsnew():
    return render_page("whatsnew.html", news=NewsItem.ordered())


@about.route("/arts.html")
def arts():
    return render_page("arts.html", artworks=Artwork.ordered())


@about.route("/philosophy.html")
def philosophy():
    return render_page("philosophy.html")
