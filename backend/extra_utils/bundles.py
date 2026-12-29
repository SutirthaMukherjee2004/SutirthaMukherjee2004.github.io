"""The styles and scripts of a page as one file each, so a page needs two requests instead of fifty.

They are written to static/all/ from static/css/ and static/js/, which stay as they are: change a file there and the
bundles are made anew. Of the 2,000 Bootstrap icons only those the website uses are inside, together with their font.
"""
import base64
import hashlib
import io
import json
import os
import posixpath
import re
from functools import lru_cache
from pathlib import Path

from config import BASE_DIR, BROWSER, DATA_DIR, STATIC_DIR

FOLDER = STATIC_DIR / "all"
LIST = FOLDER / "list.json"  # {"stamp", "files": {name: fingerprint}, "icons": [name]}
FIRST = ["shell", "content", "figures", "research", "pub-links", "work", "drawer", "controls", "light-theme"]
LAST = ["icons", "mobile", "light-fixes"]
OWNER_STYLES = ["css/tools/owner.css", "css/tools/editor.css"]
OWNER_SCRIPTS = ["tools/owner.js", "tools/sort.js", "tools/undo.js", "tools/editor.js"]
MAKER = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()  # of the program that is running, not of the file as it is later
ICONS = "vendor/bootstrap-icons/bootstrap-icons.min.css"
FORMULAS = "vendor/katex/katex.min.css"

_IMPORT = re.compile(r"""^import\s+(?:\{([^}]*)\}\s*from\s*)?['"](\.[^'"]+)['"];?[^\S\n]*$""", re.M)
_EXPORT = re.compile(r"^export\s+((?:async\s+)?function|const|let|class)\s+(\w+)", re.M)
_AWAIT = re.compile(r"^(?!\s|//|/?\*|(?:export\s+)?async\b).*\bawait\b", re.M)
_ICON = re.compile(r"\.bi-([a-z0-9-]+)::before\{content:\"\\([0-9a-f]+)\"\}")


# --- what a page needs

def styles(page, owner):
    shared = [[f"css/shared/{name}.css" for name in names] for names in (FIRST, LAST)]
    return [*shared[0], *(page.styles or []), *shared[1], ICONS, *(OWNER_STYLES if owner else [])]


def scripts(page, owner):
    return ["main.js", *(page.scripts or []), *(OWNER_SCRIPTS if owner else [])]


def name_of(page, owner):
    """Pages with the same files share a bundle: "home", "movies-private", "plain" ..."""
    parts = [posixpath.splitext(posixpath.basename(path))[0] for path in page.styles or []]
    parts = ["home"] if "css/home/profile.css" in (page.styles or []) else parts
    return "-".join(parts or ["plain"]) + ("-owner" if owner else "")


def page_files(page, owner):
    """The addresses of the styles and scripts of a page, for templates/base.html."""
    known, name = current(), name_of(page, owner)
    if f"{name}.css" in known["files"]:
        return {kind: [f"all/{name}.{kind}?v={known['files'][f'{name}.{kind}']}"] for kind in ("css", "js")}
    return {"css": styles(page, owner), "js": [f"js/{path}" for path in scripts(page, owner)]}


def finish(html, root):
    """What only some pages need: the files for formulas, and all icons where one is used that is not in the bundle."""
    more, known = "", current()["icons"]
    if known and set(re.findall(r"\bbi-([a-z0-9-]+)", html)) - set(known):
        more += f'<link rel="stylesheet" href="{root}{ICONS}">\n'
    if re.search(r"\$[^$<]+\$|\\\(|\\\[|\\begin\{", html.partition("<body")[2]):
        more += f'<link rel="stylesheet" href="{root}{FORMULAS}">\n'
        more += "".join(f'<link rel="preload" as="script" href="{root}vendor/katex/{name}">\n'
                        for name in ("katex.min.js", "contrib/auto-render.min.js"))
    return html.replace("</head>", f"{more}</head>", 1)


# --- making them

def current():
    stamp = None if BROWSER else _stamp()
    known = _read(LIST.stat().st_mtime_ns if LIST.exists() else 0)
    if BROWSER or known["stamp"] == stamp:
        return known
    return make()


@lru_cache(maxsize=2)
def _read(_changed):
    return json.loads(LIST.read_text()) if LIST.exists() else {"stamp": None, "files": {}, "icons": []}


def _stamp():
    files = [*(STATIC_DIR / "css").rglob("*.css"), *(STATIC_DIR / "js").rglob("*.js"),
             *(BASE_DIR / "templates").rglob("*.html"), DATA_DIR / "pages.json"]
    facts = sorted((str(f.relative_to(f.parents[1])), f.stat().st_mtime_ns, f.stat().st_size) for f in files)
    return hashlib.sha256(json.dumps([MAKER, facts]).encode()).hexdigest()[:16]


def make():
    """Write every bundle that some page needs."""
    from models import Page
    FOLDER.mkdir(exist_ok=True)
    icons, files = used_icons(), {}
    icon_style = icon_css(icons)
    for page in Page.ordered():
        for owner in (False, True):
            name = name_of(page, owner)
            if f"{name}.css" not in files:
                files[f"{name}.css"] = _write(f"{name}.css", "\n".join(
                    icon_style if path == ICONS else css(path) for path in styles(page, owner)))
                files[f"{name}.js"] = _write(f"{name}.js", script(scripts(page, owner)))
    known = {"stamp": _stamp(), "files": files, "icons": sorted(icons)}
    _write("list.json", json.dumps(known))
    for old in FOLDER.iterdir():
        if old.name not in files and old.suffix in (".css", ".js"):
            old.unlink(missing_ok=True)
    return known


def _write(name, text):
    data, path = text.encode(), FOLDER / name
    if not path.exists() or path.read_bytes() != data:
        draft = path.with_name(f"{name}.{os.getpid()}.tmp")
        draft.write_bytes(data)
        draft.replace(path)
    return hashlib.sha256(data).hexdigest()[:10]


def css(path):
    """A style file without its comments; the addresses in it as seen from static/all/."""
    text = re.sub(r"/\*(?!!).*?\*/", "", (STATIC_DIR / path).read_text(encoding="utf-8"), flags=re.S)

    def moved(match):
        address = match[1].strip("'\" ")
        if re.match(r"data:|https?:|/|#", address):
            return match[0]
        return f'url("../{posixpath.normpath(posixpath.join(posixpath.dirname(path), address))}")'
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"url\(([^)]*)\)", moved, text)).strip()


def script(entries):
    """JavaScript modules in one file. Each keeps its own names, and runs once, after those it imports. An error in one
    of the entries does not stop the others, as with files of their own."""
    js, bodies, waits = STATIC_DIR / "js", {}, set()  # waits: modules with an await outside of any function, or that import one

    def add(path, above=()):
        name = path.relative_to(js).as_posix()
        if name in above:
            raise ValueError(f"{name} imports itself through {' > '.join(above)}")
        if name in bodies:
            return name
        text = path.read_text(encoding="utf-8")

        def imported(match):
            other = add((path.parent / match[2]).resolve(), (*above, name))
            names = re.sub(r"(\w+)\s+as\s+(\w+)", r"\1: \2", (match[1] or "").strip().rstrip(","))
            made = f"use('{other}')"
            if other in waits:
                waits.add(name)
                made = f"await {made}"
            return f"const {{ {names} }} = {made};" if names else f"{made};"
        if _AWAIT.search(text):
            waits.add(name)
        text = _IMPORT.sub(imported, text)
        names = [match[2] for match in _EXPORT.finditer(text)]
        text = _EXPORT.sub(r"\1 \2", text)
        text = text.replace("import.meta.url", f"new URL('../js/{name}', import.meta.url).href")
        if re.search(r"^(?:import|export)\b|\bimport\(", text, re.M):
            raise ValueError(f"js/{name}: this kind of import or export is not known to extra_utils/bundles.py")
        bodies[name] = f"'{name}': {'async ' if name in waits else ''}() => {{\n{text.strip()}\nreturn {{ {', '.join(names)} }};\n}},"
        return name

    first = [add((js / entry).resolve()) for entry in entries]
    return ("const made = {};\nconst use = (name) => made[name] || (made[name] = modules[name]());\nconst modules = {\n"
            + "\n".join(bodies.values())
            + f"\n}};\n{json.dumps(first)}.forEach(async (name) => {{ try {{ await use(name); }} catch (error) {{ reportError(error); }} }});\n")


# --- icons

@lru_cache
def all_icons():
    return dict(_ICON.findall((STATIC_DIR / ICONS).read_text(encoding="utf-8")))


def used_icons():
    folders = [BASE_DIR / name for name in ("templates", "extra_utils", "sections", "models", "routes")]
    files = [f for folder in [*folders, STATIC_DIR / "js", STATIC_DIR / "css", DATA_DIR] for f in folder.rglob("*")
             if f.suffix in (".html", ".py", ".js", ".css", ".json")]
    words = {word for f in files for word in re.findall(r"""\bbi-([a-z0-9-]+)|['"]([a-z0-9-]+)['"]""", f.read_text(encoding="utf-8"))}
    # A style file can also write the code of an icon: content: "\\f1dd".
    codes = {code.lower() for f in files if f.suffix == ".css" for code in re.findall(r"""["']\\([fF][0-9a-fA-F]{3})["']""", f.read_text(encoding="utf-8"))}
    return {word for pair in words for word in pair} & set(all_icons()) | {name for name, code in all_icons().items() if code in codes}


def icon_css(names):
    """The rules and the font of these icons only; the font lies inside the style file."""
    codes = {name: all_icons()[name] for name in sorted(names)}
    text = (STATIC_DIR / ICONS).read_text(encoding="utf-8")
    base = _ICON.sub("", re.sub(r"/\*(?!!).*?\*/", "", text, flags=re.S))
    font = base64.b64encode(small_font([int(code, 16) for code in codes.values()])).decode()
    base = re.sub(r"src:[^;}]+", f'src:url("data:font/woff2;base64,{font}") format("woff2")', base, count=1)
    return base.strip() + "".join(f'.bi-{name}::before{{content:"\\{code}"}}' for name, code in codes.items())


def small_font(codes):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    font = TTFont(STATIC_DIR / "vendor/bootstrap-icons/fonts/bootstrap-icons.woff2", recalcTimestamp=False)
    options = subset.Options(flavor="woff2", layout_features=[], notdef_outline=True)
    maker = subset.Subsetter(options)
    maker.populate(unicodes=codes)
    maker.subset(font)
    font.flavor, out = "woff2", io.BytesIO()
    font.save(out)
    return out.getvalue()
