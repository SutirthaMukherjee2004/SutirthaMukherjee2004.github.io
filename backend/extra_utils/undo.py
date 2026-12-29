"""Merging and deleting can be taken back one by one, also much later and after other changes.

data/undo.json keeps, for each of them, only what it changed in data/. Taking one back changes exactly these places
again; everything that was edited since then stays as it is. The file is part of data/, so this also works on github.io.
"""
import json
from datetime import datetime
from uuid import uuid4

from config import DATA_DIR

KEEP = 60
FILE = "undo.json"
NAMES = ("id", "slug", "src", "url", "path", "block", "href", "key", "title", "label", "source")
PASSING = {"last_updated", "sitemap"}  # of site.json: they only hold dates, except for whole entries of the sitemap
NONE = object()


def read_all():
    """Everything in data/: {file: contents}."""
    found = {}
    for path in DATA_DIR.rglob("*"):
        name = path.relative_to(DATA_DIR).as_posix()
        if path.suffix in (".json", ".html") and name != FILE:
            text = path.read_text(encoding="utf-8")
            found[name] = json.loads(text) if path.suffix == ".json" else text
    return found


def _naming(*lists):
    """The key that tells the entries of these lists apart, "" for a list of texts, or None."""
    rows = [row for one in lists for row in one]
    if all(isinstance(row, str) for row in rows):
        return "" if all(len(set(one)) == len(one) for one in lists) else None
    for key in NAMES:
        if all(isinstance(row, dict) and isinstance(row.get(key), str) for row in rows) and \
                all(len({row[key] for row in one}) == len(one) for one in lists):
            return key
    return None


def _named(rows, key):
    return {(row if key == "" else row[key]): row for row in rows}


def difference(was, now):
    """What has to be known to get from `now` back to `was`; None if they are the same."""
    if was is not NONE and now is not NONE and was == now:
        return None
    if isinstance(was, dict) and isinstance(now, dict):
        parts = {key: difference(was.get(key, NONE), now.get(key, NONE)) for key in {**was, **now}}
        return {"in": {key: part for key, part in parts.items() if part}}
    if isinstance(was, list) and isinstance(now, list):
        key = _naming(was, now)
        if key is not None:
            before, after = _named(was, key), _named(now, key)
            parts = {name: difference(before[name], after[name]) for name in before if name in after}
            return {"by": key, "order": [list(before), list(after)], "in": {name: part for name, part in parts.items() if part},
                    "gone": {name: row for name, row in before.items() if name not in after}}
    return {**({} if was is NONE else {"was": was}), **({} if now is NONE else {"now": now})}


def take_back(now, change, kept, place=""):
    """`now` without that change. Places that were edited since then are added to `kept`, and stay."""
    if change is None:
        return now
    if "by" in change:
        key = change["by"]
        if not isinstance(now, list) or (now and _naming(now) is None):
            kept.append(place)
            return now
        rows, (was, then) = _named(now, key), change["order"]
        order = [name for name in rows if name in was or name not in then]
        for name in change["gone"]:
            if name in rows:
                continue
            rows[name] = change["gone"][name]
            before = next((other for other in reversed(was[:was.index(name)]) if other in order), None)
            order.insert(order.index(before) + 1 if before is not None else 0, name)
        if [name for name in _named(now, key)] == then:
            order = was
        return [take_back(rows[name], change["in"].get(name), kept, name) for name in order]
    if "in" in change:
        if not isinstance(now, dict):
            kept.append(place)
            return now
        result = dict(now)
        for key, part in change["in"].items():
            value = take_back(result.get(key, NONE), part, kept, key)
            if value is NONE:
                result.pop(key, None)
            else:
                result[key] = value
        return result
    if now is not NONE and "now" in change and now == change["now"] or now is NONE and "now" not in change:
        return change.get("was", NONE)
    if now is NONE or now != change.get("was", NONE):
        kept.append(place)
    return now


def record(before, kind, name, on=None):
    """A new entry for the list, or None if nothing changed. `on` names the row a merge has left: "section|its name"."""
    after = read_all()
    for state in (before, after):
        site = state.get("site.json", {})
        state["site.json"] = {**{k: v for k, v in site.items() if k not in PASSING},
                              "sitemap": [{**entry, "lastmod": ""} for entry in site.get("sitemap", [])]}
    change = difference(before, after)
    if not change:
        return None
    return {"id": uuid4().hex[:12], "time": f"{datetime.now():%-d %b %Y, %H:%M}", "kind": kind, "name": name, "on": on,
            "change": change}


def write_back(entry):
    """Put data/ into the state without this change. Returns the names of what was edited since and stays."""
    kept, now = [], read_all()
    dates = {row["path"]: row["lastmod"] for row in now["site.json"]["sitemap"]}
    today = f"{datetime.now():%Y-%m-%d}"
    site = now["site.json"]
    now["site.json"] = {**site, "sitemap": [{**row, "lastmod": ""} for row in site["sitemap"]]}
    result = take_back(now, entry["change"], kept)
    result["site.json"]["sitemap"] = [{**row, "lastmod": dates.get(row["path"], today)} for row in result["site.json"]["sitemap"]]
    for name in now.keys() - result.keys():
        (DATA_DIR / name).unlink()
    for name, contents in result.items():
        text = contents if name.endswith(".html") else json.dumps(contents, ensure_ascii=False, indent=2) + "\n"
        path = DATA_DIR / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    return kept
