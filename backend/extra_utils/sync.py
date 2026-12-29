"""Keeps the SQLite database and the data/*.json files identical.

The database is what the app reads and the admin edits. The files in data/ are what
git versions, so every save is written back to them, and a changed file (after a
git pull, say) rebuilds the content tables at startup.
"""
import hashlib
import json
from datetime import date

from config import BASE_DIR, DATA_DIR
from extra_utils import undo
from extra_utils.backup import make_backup
from extra_utils.publish import publish_soon
from extra_utils.settings import DEFAULTS
from extra_utils.sidebars import one_order
from models import (Artwork, ContentBlock, Education, Experience, FeatureCard, Figure, GalleryItem, GraphLink,
                    GraphNode, Interest, LectureNote, NavItem, NewsItem, Page, Publication, PublicationFigure, Setting,
                    SidebarLink, SocialLink, Talk, TalkFigure, Topic, Translation, db)

CONTENT_MODELS = [Artwork, ContentBlock, Education, Experience, FeatureCard, Figure, GalleryItem, GraphLink,
                  GraphNode, Interest, LectureNote, NavItem, NewsItem, Page, PublicationFigure, Publication, Setting,
                  SidebarLink, SocialLink, TalkFigure, Talk, Topic, Translation]
# Models stored as one plain list per file.
LIST_FILES = {"pages": Page, "experience": Experience, "news": NewsItem, "notes": LectureNote,
              "artworks": Artwork}
# The same with figures below each entry.
WORK_FILES = {"publications": (Publication, PublicationFigure), "talks": (Talk, TalkFigure)}
GALLERY_SETTINGS = ["processing_repo", "github_media_api"]
PROFILE_SETTINGS = ["name", "tagline", "photo", "institute"]
OTHER_SETTINGS = GALLERY_SETTINGS + PROFILE_SETTINGS + ["astro_minor_courses", "data_hash", "undo"]


def _read(name):
    return json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _write(name, value):
    _write_text(DATA_DIR / f"{name}.json", json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def _write_text(path, text):
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        draft = path.with_name(path.name + ".tmp")
        draft.write_text(text, encoding="utf-8")
        draft.replace(path)  # never leaves a half-written file behind


def _names(folder, suffix="json"):
    return sorted(p.stem for p in (DATA_DIR / folder).glob(f"*.{suffix}"))


def _data_files():
    return sorted(p for p in DATA_DIR.rglob("*") if p.suffix in (".json", ".html"))


def _data_hash():
    digest = hashlib.sha256(json.dumps(DEFAULTS).encode() + (BASE_DIR / "extra_utils/words.json").read_bytes())
    for path in _data_files():
        digest.update(path.relative_to(DATA_DIR).as_posix().encode() + path.read_bytes())
    return digest.hexdigest()


def _add_all(model, rows, **extra):
    db.session.add_all(model.from_dict(row, position=i, **extra) for i, row in enumerate(rows))


def load_data():
    """Rebuild every content table from data/. User accounts are left alone."""
    # Children first, so foreign keys never dangle.
    NavItem.query.filter(NavItem.parent_id.isnot(None)).delete()
    for model in CONTENT_MODELS:
        model.query.delete()

    gallery, profile, links = _read("gallery"), _read("profile"), _read("journey/links")
    settings = {**DEFAULTS, **_read("site"), **{k: gallery[k] for k in GALLERY_SETTINGS},
                **{k: profile[k] for k in PROFILE_SETTINGS}, "astro_minor_courses": links["astro_minor_courses"],
                "undo": _read("undo") if (DATA_DIR / "undo.json").exists() else []}
    db.session.add_all(Setting(key=k, value=v, position=i) for i, (k, v) in enumerate(settings.items()))

    for name, model in LIST_FILES.items():
        _add_all(model, _read(name))
    for i, item in enumerate(_read("navigation")):
        row = NavItem.from_dict(item, position=i)
        row.children = [NavItem.from_dict(c, position=j) for j, c in enumerate(item.get("children", []))]
        db.session.add(row)
    for section, rows in _read("sidebars").items():
        _add_all(SidebarLink, rows, section=section)
    for key in _names("content"):
        db.session.add_all(ContentBlock(page_key=key, block_key=k, html=v, position=i)
                           for i, (k, v) in enumerate(_read(f"content/{key}").items()))
    for key in _names("content", "html"):
        html = (DATA_DIR / "content" / f"{key}.html").read_text(encoding="utf-8")
        db.session.add(ContentBlock(page_key=key, block_key="body", html=html))
    # Texts that came with a newer version of the program, and are not in data/ yet.
    for key, blocks in json.loads((BASE_DIR / "extra_utils/words.json").read_text(encoding="utf-8")).items():
        known = _read(f"content/{key}") if (DATA_DIR / f"content/{key}.json").exists() else {}
        db.session.add_all(ContentBlock(page_key=key, block_key=name, html=html, position=len(known) + i)
                           for i, (name, html) in enumerate(blocks.items()) if name not in known)

    _add_all(SocialLink, profile["social"])
    _add_all(Interest, [{"text": t} for t in profile["interests"]])
    _add_all(Education, profile["education"])
    _add_all(FeatureCard, profile["features"])
    for name, (model, figure) in WORK_FILES.items():
        if not (DATA_DIR / f"{name}.json").exists():  # data/ of an older version
            continue
        for i, work in enumerate(_read(name)):
            row = model.from_dict(work, position=i)
            row.figures = [figure.from_dict(f, position=j) for j, f in enumerate(work.get("figures", []))]
            db.session.add(row)
    for i, topic in enumerate(_read("research")):
        row = Topic.from_dict(topic, position=i)
        row.figures = [Figure.from_dict(p, position=j) for j, p in enumerate(topic["plots"])]
        db.session.add(row)

    summary = _read("journey/summary")
    _add_all(GraphNode, summary["nodes"], graph="summary")
    _add_all(GraphLink, summary["links"], graph="summary")
    for name in GraphNode.GRAPHS:
        _add_all(GraphNode, _read(f"journey/{name}"), graph=name)
    for name in ("structure", "prerequisites"):
        _add_all(GraphLink, links[name], graph=name)

    _add_all(GalleryItem, [item if isinstance(item, dict) else {"src": item} for item in gallery["images"]], kind="image")
    _add_all(GalleryItem, gallery["animations"], kind="animation")
    _add_all(GalleryItem, _read("private"), kind="private")
    for lang in _names("translations"):
        for kind, entries in _read(f"translations/{lang}").items():
            db.session.add_all(Translation(lang=lang, kind=kind, key=k, value=v, position=i)
                               for i, (k, v) in enumerate(entries.items()))

    db.session.add(Setting(key="data_hash", value=_data_hash(), position=len(settings)))
    db.session.commit()


def dump_data():
    """Write every content table back to data/."""
    settings = Setting.all()
    _write("site", {k: v for k, v in settings.items() if k not in OTHER_SETTINGS})
    for name, model in LIST_FILES.items():
        _write(name, [row.to_dict() for row in model.ordered()])
    _write("navigation", [n.to_dict() for n in NavItem.tree()])
    sidebars = {}
    for link in SidebarLink.query.order_by(SidebarLink.section, SidebarLink.position):
        sidebars.setdefault(link.section, []).append(link.to_dict())
    _write("sidebars", sidebars)
    for key in ContentBlock.keys():
        blocks = ContentBlock.for_page(key)
        if "body" in blocks:
            _write_text(DATA_DIR / "content" / f"{key}.html", blocks["body"])
        else:
            _write(f"content/{key}", blocks)
    _write("profile", profile_dict())
    for name, (model, _) in WORK_FILES.items():
        _write(name, [row.to_dict() for row in model.ordered()])
    _write("research", [t.to_dict() for t in Topic.ordered()])
    _write("journey/summary", {"nodes": _rows(GraphNode, "summary"), "links": _rows(GraphLink, "summary")})
    for name in GraphNode.GRAPHS:
        _write(f"journey/{name}", _rows(GraphNode, name))
    _write("journey/links", {"structure": _rows(GraphLink, "structure"),
                             "prerequisites": _rows(GraphLink, "prerequisites"),
                             "astro_minor_courses": settings["astro_minor_courses"]})
    _write("gallery", gallery_dict())
    _write("undo", settings.get("undo") or [])
    _write("private", [g.to_dict() for g in GalleryItem.ordered(kind="private")])
    for lang in Translation.languages():
        _write(f"translations/{lang}", Translation.for_language(lang))


def _rows(model, graph):
    return [row.to_dict() for row in model.ordered(graph=graph)]


def profile_dict():
    settings = Setting.all()
    return {**{k: settings[k] for k in PROFILE_SETTINGS},
            "social": [s.to_dict() for s in SocialLink.ordered()],
            "interests": [i.text for i in Interest.ordered()],
            "education": [e.to_dict() for e in Education.ordered()],
            "features": [f.to_dict() for f in FeatureCard.ordered()]}


def gallery_dict():
    settings = Setting.all()
    return {**{k: settings[k] for k in GALLERY_SETTINGS},
            "images": [g.to_dict() for g in GalleryItem.ordered(kind="image")],
            "animations": [g.to_dict() for g in GalleryItem.ordered(kind="animation")]}


def save(*urls, change=None):
    """Commit a change made through the admin or the API, and mirror it to data/.

    `urls` are the pages it shows on; their sitemap dates are set to today.
    With automatic publishing on, the live site follows a few seconds later.
    `change` is (kind, name, on) of a merge or a deletion, so that extra_utils/undo.py can take it back.
    """
    today, sitemap = date.today().isoformat(), Setting.get("sitemap")
    paths = {"" if url == "index.html" else url for url in urls}
    db.session.get(Setting, "sitemap").value = [
        {**entry, "lastmod": today} if entry["path"] in paths else entry for entry in sitemap]
    db.session.get(Setting, "last_updated").value = f"Last updated {date.today():%-d %B %Y}"
    one_order()
    db.session.commit()
    make_backup()  # data/ still holds the state before this change
    before = undo.read_all() if change else None
    dump_data()
    if change and (entry := undo.record(before, *change)):
        _undo_list([entry, *Setting.undo_list()][:undo.KEEP])
    db.session.get(Setting, "data_hash").value = _data_hash()
    db.session.commit()
    publish_soon()


def update_tables():
    """After a change in models/, rebuild the content tables; data/ holds everything in them."""
    inspector = db.inspect(db.engine)
    tables = [model.__table__ for model in CONTENT_MODELS]
    if any({c.name for c in table.columns} != {c["name"] for c in inspector.get_columns(table.name)}
           for table in tables):
        db.metadata.drop_all(db.engine, tables=tables)
        db.create_all()


def sync():
    update_tables()
    stored = db.session.get(Setting, "data_hash")
    if stored is None or stored.value != _data_hash():
        load_data()


def _undo_list(entries):
    row = db.session.get(Setting, "undo")
    if row is None:
        row = Setting(key="undo", position=0)
        db.session.add(row)
    row.value = entries
    _write("undo", entries)


def bring_back(entry_id):
    """Take one merge or deletion back. Returns (its entry, what was edited since then and stays), or None."""
    entries = Setting.undo_list()
    entry = next((e for e in entries if e["id"] == entry_id), None)
    if not entry:
        return None
    make_backup()
    kept = undo.write_back(entry)
    load_data()
    _undo_list([e for e in Setting.undo_list() if e["id"] != entry_id])
    save()
    return entry, kept
