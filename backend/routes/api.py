"""REST API, version 1.

Reading is public. Writing needs the admin: either the login session or HTTP Basic
(email and password). Every address also works with .json at the end; that is the
form freeze.py writes to disk, so GitHub Pages can answer the same GET requests.

    GET    /api/v1/publications          list
    POST   /api/v1/publications          create
    GET    /api/v1/publications/<id>     read
    PUT    /api/v1/publications/<id>     change the given fields
    DELETE /api/v1/publications/<id>     delete
    PUT    /api/v1/publications/order    {"ids": ["one", "two"]} puts these into this order; works for every list
    POST   /api/v1/publications/<id>/merge  {"with": "two"} puts the other one into this one; works for every list
    GET    /api/v1/undo                  what was merged or deleted (admin); POST /api/v1/undo/<id> takes one back
    GET    /api/v1/settings              name, photo, notes ... of the whole website (admin); PUT changes them
    GET    /api/v1/arxiv                 the owner's papers on arXiv (admin)
    POST   /api/v1/arxiv                 {"id": "2612.02490"} adds one with its coauthors and figures
"""
from functools import wraps

from flask import Blueprint, request
from flask_restful import Api, Resource, abort
from markupsafe import Markup
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from config import API_PREFIX
from extra_utils import arxiv, settings
from extra_utils.academic_graph import full_graph, graph_part
from extra_utils.accounts import authenticate
from extra_utils.media import is_original
from extra_utils.pull import pull
from extra_utils.stats import publication_stats
from extra_utils.sync import bring_back, gallery_dict, profile_dict, save
from models import ContentBlock, GalleryItem, NavItem, Page, Publication, Setting, Talk, Topic, Translation, db
from sections import SECTIONS
from sections.base import ValidationError

from .auth import current_user

api_blueprint = Blueprint("api", __name__, url_prefix=API_PREFIX)
api = Api(api_blueprint)


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        basic = request.authorization
        if basic and basic.type == "basic":
            user = authenticate(basic.username, basic.password, request.remote_addr)
        else:
            user = current_user()
        if not user or user.role != "admin":
            abort(401, message="Login required")
        return f(*args, **kwargs)
    return wrapper


def json_body():
    try:
        body = request.get_json()
    except (BadRequest, UnsupportedMediaType):
        body = None
    if not isinstance(body, dict):
        abort(400, message="Send a JSON object")
    return body


def find_row(section, item_id):
    """Look a row up by its slug (publications, research) or its number."""
    row = None
    if hasattr(section.model, "slug"):
        row = section.model.query.filter_by(slug=item_id).first()
    elif item_id.isdigit():
        row = db.session.get(section.model, int(item_id))
    if row is None or row not in section.rows():
        abort(404, message=f"{section.singular} not found")
    return row


def shown(section, row):
    """A row as the caller may see it: only the owner gets the addresses of original pictures."""
    data = section.public(row)
    if current_user():
        return data
    return {key: [{k: v for k, v in plot.items() if k != "full"} for plot in value] if key in ("plots", "previewPlots") else value
            for key, value in data.items() if key != "full" and not (key == "pdf" and is_original(value))}


class SectionList(Resource):
    def __init__(self, section):
        self.section = section

    def get(self):
        return [shown(self.section, row) for row in self.section.rows()]

    @admin_required
    def post(self):
        body = json_body()
        try:
            row = self.section.create(self.section.clean(body), body.get(self.section.scope))
        except ValidationError as error:
            db.session.rollback()
            abort(400, message=str(error))
        save(*self.section.urls(row))
        pull(self.section, row)
        return self.section.public(row), 201


class SectionItem(Resource):
    def __init__(self, section):
        self.section = section

    def get(self, item_id):
        return shown(self.section, find_row(self.section, item_id))

    @admin_required
    def put(self, item_id):
        row = find_row(self.section, item_id)
        pdf = getattr(row, "pdf", None)
        try:
            self.section.apply(row, self.section.clean(json_body(), partial=True))
        except ValidationError as error:
            db.session.rollback()
            abort(400, message=str(error))
        save(*self.section.urls(row))
        pull(self.section, row, pdf)
        return self.section.public(row)

    @admin_required
    def delete(self, item_id):
        row = find_row(self.section, item_id)
        urls, name = self.section.urls(row), Markup(self.section.name(row)).striptags()[:160]
        self.section.delete(row)
        save(*urls, change=("delete", f"{self.section.singular}: {name}"))
        return "", 204


class SectionOrder(Resource):
    def __init__(self, section):
        self.section = section

    @admin_required
    def put(self):
        ids = json_body().get("ids")
        if not isinstance(ids, list) or not ids:
            abort(400, message="Send {\"ids\": [...]}")
        rows = [find_row(self.section, str(item)) for item in ids]
        try:
            self.section.arrange(rows)
        except ValidationError as error:
            abort(400, message=str(error))
        save(*{url: None for row in rows for url in self.section.urls(row)})
        return {"ids": ids}


class SectionMerge(Resource):
    """POST {"with": id} puts everything of that entry into this one and removes it."""

    def __init__(self, section):
        self.section = section

    @admin_required
    def post(self, item_id):
        row, other = find_row(self.section, item_id), find_row(self.section, str(json_body().get("with", "")))
        urls = {*self.section.urls(row), *self.section.urls(other)}
        names = " → ".join(Markup(self.section.name(one)).striptags()[:160] for one in (other, row))
        try:
            self.section.merge(row, other)
        except ValidationError as error:
            db.session.rollback()
            abort(400, message=str(error))
        save(*urls, change=("merge", names, self.section.mark(row)))
        return self.section.public(row)


class Undo(Resource):
    """What was merged or deleted, newest first; POST /undo/<id> takes one of them back."""

    @admin_required
    def get(self, entry_id=None):
        return [{k: v for k, v in entry.items() if k != "change"} for entry in Setting.undo_list()]

    @admin_required
    def post(self, entry_id=None):
        done = bring_back(entry_id)
        if not done:
            abort(404, message="Nothing to take back here")
        return {"name": done[0]["name"], "kept": done[1]}


class Settings(Resource):
    @admin_required
    def get(self):
        return settings.editable()

    @admin_required
    def put(self):
        try:
            settings.change(json_body())
        except settings.SettingError as error:
            db.session.rollback()
            abort(400, message=str(error))
        save()
        return settings.editable()


class MovieHeadings(Resource):
    """The headings on the Movies page: {"0": "Physics ...", "1": ...}. A new name goes to all movies below it, and
    {"order": [2, 0, 1]} puts the headings, with their movies, into this order. {"merge": [0, 2]} puts the movies of the
    second heading below the first."""

    def get(self):
        return {str(number): name for number, (name, _) in enumerate(GalleryItem.groups())}

    @admin_required
    def put(self):
        groups, body = GalleryItem.groups(), json_body()
        order, pair = body.pop("order", None), body.pop("merge", None)
        if pair is not None:
            if not isinstance(pair, list) or len(set(pair)) != 2 or not set(pair) <= set(range(len(groups))):
                abort(400, message="merge holds the numbers of two headings")
            GalleryItem.merge_groups(*pair)
            groups = GalleryItem.groups()
        if order is not None:
            if not isinstance(order, list) or sorted(map(str, order)) != sorted(map(str, range(len(groups)))):
                abort(400, message="order holds the number of every heading once")
            rows = [item for number in order for item in groups[int(number)][1]]
            for position, item in enumerate(rows):
                item.position = position
        for number, name in body.items():
            if not number.isdigit() or int(number) >= len(groups) or not isinstance(name, str) or not name.strip():
                abort(400, message="A heading needs a text")
            for item in groups[int(number)][1]:
                item.group = name.strip()
        save("teaching/movies/index.html")
        return self.get()


class Content(Resource):
    """The editable text of one page, as {block: html}."""

    def get(self, key):
        return ContentBlock.for_page(key) or abort(404, message="Page text not found")

    @admin_required
    def put(self, key):
        blocks = {b.block_key: b for b in ContentBlock.ordered(page_key=key)}
        body = json_body()
        unknown = [k for k in body if k not in blocks]
        if unknown or not all(isinstance(v, str) for v in body.values()):
            abort(400, message=f"Unknown block: {unknown[0]}" if unknown else "Every block must be text")
        for name, html in body.items():
            blocks[name].html = html
        save(*(p.url for p in Page.query.filter_by(content=key)))
        return ContentBlock.for_page(key)


class TranslationList(Resource):
    def get(self, lang):
        if lang not in Translation.languages():
            abort(404, message="Language not found")
        return Translation.for_language(lang)


class Arxiv(Resource):
    @admin_required
    def get(self):
        try:
            return arxiv.find_papers()
        except arxiv.ArxivError as error:
            abort(502, message=str(error))

    @admin_required
    def post(self):
        number = arxiv.ARXIV_ID.search(str(json_body().get("id", "")))
        if not number:
            abort(400, message="id must be an arXiv number or link")
        try:
            row = arxiv.add_paper(number.group(1))
        except arxiv.ArxivError as error:
            db.session.rollback()
            abort(502, message=str(error))
        save("index.html", "publications.html")
        return SECTIONS["publications"].public(row), 201


# Read-only views the website uses, assembled from several tables.
VIEWS = {
    "index": lambda: {"endpoints": public_urls()},
    "navigation": lambda: [item.to_dict() for item in NavItem.tree()],
    "pages": lambda: [{"url": p.url, "description": p.description} for p in Page.ordered()],
    "profile": profile_dict,
    "publications/stats": lambda: publication_stats(Publication.ordered()),
    "journey/summary": lambda: graph_part("summary"),
    "journey/graph": full_graph,
    "gallery": gallery_dict,
}


class View(Resource):
    def __init__(self, view):
        self.view = view

    def get(self):
        return self.view()


def register(resource, path, endpoint, *args):
    api.add_resource(resource, f"/{path}.json", f"/{path}", endpoint=endpoint, resource_class_args=args)


for name, view in VIEWS.items():
    register(View, name, name.replace("/", "_"), view)
for section in SECTIONS.values():
    if section.private:
        continue
    register(SectionList, section.key, f"{section.key}_list", section)
    register(SectionOrder, f"{section.key}/order", f"{section.key}_order", section)
    register(SectionMerge, f"{section.key}/<item_id>/merge", f"{section.key}_merge", section)
    register(SectionItem, f"{section.key}/<item_id>", f"{section.key}_item", section)
register(Arxiv, "arxiv", "arxiv")
register(Undo, "undo", "undo")
register(Undo, "undo/<entry_id>", "undo_one")
register(Settings, "settings", "settings")
register(MovieHeadings, "movie-headings", "movie-headings")
register(Content, "content/<key>", "content")
register(TranslationList, "translations/<lang>", "translations")

PUBLIC_LISTS = ["publications", "talks", "research", "experience", "education", "notes", "news"]


def public_urls():
    """The GET addresses that freeze.py writes to disk."""
    names = list(VIEWS) + PUBLIC_LISTS
    names += [f"publications/{p.slug}" for p in Publication.ordered()]
    names += [f"research/{t.slug}" for t in Topic.ordered()]
    names += [f"talks/{t.slug}" for t in Talk.ordered()]
    names += [f"translations/{lang}" for lang in Translation.languages()]
    names += [f"content/{key}" for key in ContentBlock.keys()]
    return [f"{API_PREFIX}/{name}.json" for name in names]
