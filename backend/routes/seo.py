from urllib.parse import unquote

from flask import Blueprint, Response, render_template, request

from config import IMAGE_SUFFIXES
from extra_utils.settings import own_photos
from models import Setting

seo = Blueprint("seo", __name__)


@seo.after_app_request
def hide_images_from_search(response):
    """Where a real server answers, say it in the image itself as well."""
    if response.mimetype.startswith("image/") and unquote(request.path).lstrip("/") not in own_photos():
        response.headers["X-Robots-Tag"] = "noindex, noimageindex"
    return response


@seo.route("/robots.txt")
def robots():
    name = "robots_private.txt" if Setting.get("private") else "robots.txt"
    return Response(render_template(f"seo/{name}", image_suffixes=IMAGE_SUFFIXES), mimetype="text/plain")


@seo.route("/sitemap.xml")
def sitemap():
    private = Setting.get("private")
    entries = [e for e in Setting.get("sitemap") if e["public"] or not private]
    return Response(render_template("seo/sitemap.xml", entries=entries), mimetype="application/xml")
