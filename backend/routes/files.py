"""Everything in static/ (css, js, icons) and media/ (pictures, papers, movies).

Both are served from the root of the website, so media/images/x.png is /images/x.png,
exactly as on GitHub Pages.
"""
from flask import Blueprint, send_from_directory

from config import MEDIA_DIR, STATIC_DIR

files = Blueprint("files", __name__)


@files.record
def add_rule(state):
    # Named "static" so that url_for("static", filename=...) works as usual.
    state.app.add_url_rule("/<path:filename>", "static", serve)


def serve(filename):
    folder = STATIC_DIR if (STATIC_DIR / filename).is_file() else MEDIA_DIR
    return send_from_directory(folder, filename)
