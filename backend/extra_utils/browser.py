"""The app inside a browser on github.io (js/vault/worker.js): answers requests and tells what was changed.

There the pictures and movies are empty files with the right names; the browser shows the real ones itself.
"""
import hashlib
import json
import mimetypes

from config import BASE_DIR, INSTANCE_DIR, MEDIA_DIR, PRIVATE_DIR, STATIC_DIR

OWNER = {"website.owner": True}
app = client = None
_files = {}   # media files as they are on GitHub: {path: size here}
_data = None  # fingerprint of data/ as it is on GitHub
_sent = None  # both, as they were when changes() was asked last


def start(media, numbers):
    global app, client
    for path in media:
        folder = BASE_DIR if path.startswith("private/") else MEDIA_DIR
        if not (STATIC_DIR / path).exists() and not path.startswith(("css/", "js/", "all/", "vendor/")) and path != "sw.js":
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch()
    PRIVATE_DIR.mkdir(exist_ok=True)
    (INSTANCE_DIR / "vault.json").write_text("{}")  # the key itself stays with the browser
    from app import app as made
    app, client = made, made.test_client()
    from extra_utils.ids import renumber
    with app.app_context():
        renumber(json.loads(numbers))
    saved()


def answer(method, url, kind, body, state):
    from extra_utils import publish
    publish.browser_state = json.loads(state)
    response = client.open(url, method=method, data=body.to_bytes() if body else None, content_type=kind or None,
                           environ_overrides=OWNER)
    return response.status_code, [list(pair) for pair in response.headers if pair[0] != "Set-Cookie"], response.data


def flash(text, kind):
    with client.session_transaction(environ_overrides=OWNER) as session:
        session["_flashes"] = [*session.get("_flashes", []), (kind, text)]


def fetch(url):
    """A file from the network. The program runs in a worker of its own, so it may wait for the answer."""
    from js import XMLHttpRequest
    request = XMLHttpRequest.new()
    request.open("GET", url, False)
    request.responseType = "arraybuffer"
    try:
        request.send()
    except Exception as error:  # the browser does not say more: no network, or a website that refuses other pages
        raise OSError("no answer") from error
    if request.status != 200:
        raise OSError(f"answer {request.status}")
    return request.response.to_bytes()


def _media():
    found = {}
    for folder, start_ in ((MEDIA_DIR, MEDIA_DIR), (PRIVATE_DIR, BASE_DIR)):
        for path in folder.rglob("*"):
            if path.is_file():
                found[path.relative_to(start_).as_posix()] = path.stat().st_size
    return found


def _fingerprint():
    from extra_utils.sealed import data_zip
    return hashlib.sha256(data_zip()).hexdigest()


def saved():
    """What changes() handed out last is on GitHub now. Anything changed since then still has to go there."""
    global _files, _data, _sent
    _files, _data = _sent or (_media(), _fingerprint())
    _sent = None


def changes(all_files):
    """What js/vault/github.js has to send, or None."""
    global _sent
    from extra_utils.ids import numbers
    from extra_utils.media import is_original
    from extra_utils.sealed import data_zip, owner_pages, ratios, with_charset
    from freeze import open_files, visitor_pages
    from models import Setting
    media = _media()
    if not all_files and media == _files and _fingerprint() == _data:
        return None
    _sent = media, _fingerprint()
    files = [{"path": path, "data": data, "type": with_charset(kind), "p": 1} for path, data, kind in owner_pages(app)]
    files.append({"path": "vault/data.zip", "data": data_zip(), "type": "application/zip", "x": 1})
    files.append({"path": "vault/ratios.json", "data": json.dumps(ratios()).encode(), "type": "application/json; charset=utf-8", "x": 1})
    for path, size in media.items():
        if size and _files.get(path) != size:
            folder = BASE_DIR if path.startswith("private/") else MEDIA_DIR
            files.append({"path": path, "data": (folder / path).read_bytes(),
                          "type": with_charset(mimetypes.guess_type(path)[0] or "application/octet-stream"),
                          **({"x": 1} if path.startswith("private/") or is_original(path) else {})})
    with app.app_context():
        files.append({"path": "vault/ids.json", "data": json.dumps(numbers()).encode(), "type": "application/json; charset=utf-8", "x": 1})
        private = bool(Setting.get("private"))
        still_open = list(open_files()) if private else []
    visitors = [{"path": path, "data": data} for path, data in visitor_pages(app, private).items()]
    return {"private": private, "files": files, "visitors": [*visitors, {"path": ".nojekyll", "data": b""}],
            "open": still_open, "removed": [path for path in _files if path not in media]}
