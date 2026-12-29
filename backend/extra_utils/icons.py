"""The icons of links: a brand's own logo from templates/icons/, or a Bootstrap icon."""
import re

from flask import current_app
from markupsafe import Markup

from config import BASE_DIR

BRANDS = sorted(path.stem for path in (BASE_DIR / "templates/icons").glob("*.svg"))


def icon(name):
    if name in BRANDS:
        return Markup(current_app.jinja_env.get_template(f"icons/{name}.svg").render())
    return Markup('<i class="bi {}" aria-hidden="true"></i>').format(re.sub(r"[^\w -]", "", name or ""))
