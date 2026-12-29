from flask import Blueprint

from .utils import render_page

tools = Blueprint("tools", __name__)


@tools.route("/tools/calendar-preview.html")
def calendar_preview():
    return render_page("tools/calendar-preview.html")
