"""The owner's private page. On GitHub Pages it is encrypted and opens with the log in, see extra_utils/sealed.py."""
from flask import Blueprint, send_from_directory

from config import PRIVATE_DIR
from models import GalleryItem

from .auth import current_user, role_required
from .utils import render_page

private = Blueprint("private", __name__)
URL = "private.html"


@private.route(f"/{URL}")
def page():
    user = current_user()
    if not user or user.role != "admin":
        return render_page(URL)
    return render_page(URL, movies=GalleryItem.ordered(kind="private"),
                       private_address=lambda name: f"private/{name}")


@private.route("/private/<path:name>")
@role_required("admin")
def file(name):
    return send_from_directory(PRIVATE_DIR, name)
