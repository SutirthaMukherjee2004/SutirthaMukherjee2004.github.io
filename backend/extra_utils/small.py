"""Smaller copies of the pictures, so a logo of 64 pixels does not load a file of 2,000.

A page names all sizes (srcset) and the browser takes the one that fits the screen; the picture itself stays as it is
and is still used where it is needed, for example on a large sharp screen. The copies are made when a page shows a
picture for the first time: media/images/tifr.png has media/small/320/images/tifr.png.webp and so on.
"""
import html as text
import json
import posixpath
import re
from urllib.parse import quote, unquote

from markupsafe import Markup

from config import BROWSER, INSTANCE_DIR, MEDIA_DIR
from extra_utils.media import image_shape, is_original, webp

WIDTHS = (320, 480, 800, 1200)
KINDS = (".png", ".jpg", ".jpeg", ".jfif", ".webp")
KNOWN = INSTANCE_DIR / "small.json"  # {picture: [its size and time, the widths that are worth it]}
_known = None


def address(name, width):
    return f"small/{width}/{name}.webp"


def widths(name):
    """The copies there are of a picture in media/. On this computer they are made when they are missing."""
    path = MEDIA_DIR / name
    if not name.lower().endswith(KINDS) or is_original(name) or name.startswith("small/") or not path.is_file():
        return []
    if BROWSER and not path.stat().st_size:  # an empty stand-in, see extra_utils/browser.py
        return [width for width in WIDTHS if (MEDIA_DIR / address(name, width)).exists()]
    global _known
    if _known is None:
        _known = json.loads(KNOWN.read_text()) if KNOWN.exists() else {}
    mark, facts = [path.stat().st_size, path.stat().st_mtime_ns], _known.get(name)
    if not facts or facts[0] != mark or any(not (MEDIA_DIR / address(name, width)).exists() for width in facts[1]):
        _known[name] = facts = [mark, _make(path, name)]
        draft = KNOWN.with_suffix(".tmp")
        draft.write_text(json.dumps(_known))
        draft.replace(KNOWN)
    return facts[1]


def _make(path, name):
    """Only copies that save something: clearly less wide, and at least a quarter lighter."""
    from PIL import Image
    from extra_utils.media import MediaError, open_image
    made, limit = [], path.stat().st_size * .75
    try:
        with Image.open(path) as image:
            if getattr(image, "is_animated", False):
                return []
        image = open_image(path)
    except (OSError, MediaError):
        return []
    for width in reversed(WIDTHS):
        target = MEDIA_DIR / address(name, width)
        if image.width < width * 1.2:
            continue
        webp(image, target, (width, image.height))
        if target.stat().st_size < limit:
            made.insert(0, width)
            limit = target.stat().st_size
        else:
            target.unlink()
    return made


def _place(base, src):
    """The name of a picture in media/, from its address on a page."""
    return posixpath.normpath("/" + re.sub(r"^(\.\./)+", "", base) + unquote(src).split("?")[0]).lstrip("/")


def sizes(root, base, src, shown):
    """The attributes srcset and sizes for a picture that is `shown` so wide: pixels, or a CSS length."""
    name = _place(base, src)
    found = widths(name)
    if not found:
        return ""
    own = [(f"{base}{src}", image_shape(name)[1])]
    listed = ", ".join(f"{quote(where, safe='/.%')} {width}w"
                       for where, width in [(root + address(name, width), width) for width in found] + own)
    shown = f"{round(shown)}px" if isinstance(shown, (int, float)) else shown
    return Markup(' srcset="{}" sizes="{}"').format(listed, shown)


def slides(images):
    """The pictures of a project, relative to research/, as they play in a window of 360 pixels on the home page."""
    def smaller(src):
        name = posixpath.normpath(f"research/{src}")
        found = [width for width in widths(name) if width > 700]
        return f"../{address(name, found[0])}" if found else src
    return [{**image, "src": smaller(image["src"])} for image in images]


def in_text(html, root):
    """The same for the pictures inside a text. The first one is loaded at once, the others when they come near."""
    count = 0

    def better(match):
        nonlocal count
        tag, count = match[0], count + 1
        src = re.search(r'\ssrc="([^"]+)"', tag)
        if not src or "srcset=" in tag:
            return tag
        more = str(sizes(root, "", text.unescape(src[1]), "(max-width: 900px) 92vw, 480px"))
        if count > 1 and " loading=" not in tag:
            more += ' loading="lazy"'
        if " decoding=" not in tag:
            more += ' decoding="async"'
        return f"<img{more}{tag[4:]}"
    return re.sub(r"<img\b[^>]*>", better, html)
