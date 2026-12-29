from urllib.parse import urljoin

from flask import abort, render_template, request, url_for

from extra_utils import bundles, small, vault
from models import ContentBlock, Page, Setting
from routes.auth import current_user
from routes.privacy import hidden


def render_page(url, **context):
    page = Page.get(url)
    if page is None:
        abort(404)
    if hidden():
        if not request.environ.get("website.frozen"):
            return render_template("private.html", login=url_for("auth.login", next=request.path))
        # GitHub Pages cannot check a password. Either the browser does (extra_utils/sealed.py), or a server that runs
        # this program: then visitors are passed on to the same page there.
        server = Setting.get("login_url")
        if not server and vault.ready():
            return render_template("vault/closed.html")
        return render_template("private.html", login=server and urljoin(server, "/login"),
                               server=server and urljoin(server, "/" + url))
    text = ContentBlock.for_page(page.content) if page.content else {}
    if not current_user():  # the owner edits the texts on the page and gets them as they are
        text = {key: small.in_text(html, page.root) for key, html in text.items()}
    return bundles.finish(render_template(page.template, page=page, root=page.root, text=text, **context), page.root)
