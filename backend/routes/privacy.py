"""While "Hide the website" is on, only the logged-in owner sees the site."""
from flask import Blueprint, abort, request, session

from extra_utils.accounts import authenticate
from extra_utils.media import is_original
from models import Setting
from routes.auth import current_user

privacy = Blueprint("privacy", __name__)
ADMIN_FILES = {"css/tools/panel.css", "js/tools/panel.js", "js/tools/panel-theme.js", "vendor/bootstrap/bootstrap.min.css", "vendor/bootstrap-icons/bootstrap-icons.min.css",
               "vendor/bootstrap-icons/fonts/bootstrap-icons.woff2"}


def hidden():
    return Setting.get("private") and not current_user()


@privacy.before_app_request
def protect_files_and_data():
    """Pages answer with "Access denied" in render_page; files and the API are refused here."""
    if request.endpoint == "static" and is_original(request.view_args["filename"]) and not current_user():
        abort(403)
    if request.method not in ("GET", "HEAD") or not hidden():
        return  # writing always needs the admin, see routes/api.py
    if request.endpoint == "static":
        name = request.view_args["filename"]
        if name not in ADMIN_FILES and name not in Setting.get("public_when_private"):
            abort(403)
    elif request.blueprint == "api":
        basic = request.authorization
        if not (basic and authenticate(basic.username, basic.password, request.remote_addr)):
            abort(403)


@privacy.after_app_request
def keep_owner_pages_out_of_the_cache(response):
    """After logging out, the Back button must not show the admin again."""
    if session.get("user_id") and response.mimetype in ("text/html", "application/json"):
        response.headers["Cache-Control"] = "no-store"
    return response
