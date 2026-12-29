"""The whole website, encrypted, on GitHub Pages: only the owner can open it, with the log in there.

GitHub Pages hands every file to everybody and runs no programs. So every page and file is encrypted before it
leaves this computer (AES-256-GCM, with the key of extra_utils/vault.py) and lies there under a name that says
nothing. Visitors get "Access denied". After the log in, static/sw.js opens the files in the browser, and
static/js/vault/ runs this Flask app there too (Python for browsers, Pyodide), so /admin works without a server.

vault/lock.json    the key, locked with the password
vault/index.bin    the list of files: {path: {b: sealed name, n: size, t: type, p: made by Flask, g and s: the names
                   git gives to the open and the sealed contents}}; v grows with every change, `other` is the last
                   commit with the other visibility, `token` the sealed access key with which the browser saves
"""
import hashlib
import hmac
import io
import json
import mimetypes
import os
import time
import zipfile
from pathlib import Path

from config import (BASE_DIR, DATA_DIR, INSTANCE_DIR, MAX_FILE_BYTES, MEDIA_DIR, PAGES_BRANCH, PAGES_REPOSITORY, PRIVATE_DIR,
                    STATIC_DIR)
from extra_utils import vault

CHUNK = 1 << 20
CACHE = INSTANCE_DIR / "sealed"          # the encrypted copies, so unchanged files are not made again
FACTS = INSTANCE_DIR / "sealed.json"     # what is known about each file, so unchanged files are not even read again
OPEN_FILES = ["sw.js", "js/vault/crypto.js", "js/vault/unlock.js"]  # the log in itself
CODE = ["app.py", "config.py", "freeze.py", "sections", "models", "routes", "extra_utils", "templates"]
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("image/webp", ".webp")


def git_name(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def seal(name, data):
    """In pieces of 1 MiB, each tied to its name and place, so a browser can open any part of a movie."""
    key, box = vault.key(), vault.box()
    out = []
    for number in range(max(1, -(-len(data) // CHUNK))):
        piece, label = data[number * CHUNK:(number + 1) * CHUNK], f"{name}|{number}|{len(data)}".encode()
        nonce = hmac.new(key, b"piece" + label + b"\0" + piece, "sha256").digest()[:12]
        out.append(nonce + box.encrypt(nonce, piece, label))
    return b"".join(out)


def unseal(name, size, data):
    box, out = vault.box(), []
    for number, at in enumerate(range(0, len(data), CHUNK + 28)):
        piece = data[at:at + CHUNK + 28]
        out.append(box.decrypt(piece[:12], piece[12:], f"{name}|{number}|{size}".encode()))
    return b"".join(out)


def seal_list(index):
    nonce = hashlib.sha256(vault.key() + str(index["v"]).encode() + json.dumps(index).encode()).digest()[:12]
    return nonce + vault.box().encrypt(nonce, json.dumps(index).encode(), b"index")


def open_list(data):
    return json.loads(vault.box().decrypt(data[:12], data[12:], b"index"))


class Sealer:
    def __init__(self):
        CACHE.mkdir(parents=True, exist_ok=True)
        self.facts = json.loads(FACTS.read_text()) if FACTS.exists() else {}
        self.kept, self.files = {}, {}

    def _seal(self, path, data):
        name = "vault/" + hmac.new(vault.key(), path.encode() + b"\0" + hashlib.sha256(data).digest(), "sha256").hexdigest()[:32] + ".bin"
        copy = CACHE / Path(name).name
        sealed = seal(name, data)
        if not copy.exists():
            draft = copy.with_suffix(".tmp")
            draft.write_bytes(sealed)
            draft.replace(copy)
        return {"b": name, "n": len(data), "g": git_name(data), "s": git_name(sealed)}

    def add(self, path, data, kind=None, **more):
        """Contents that Flask made."""
        kind = kind or mimetypes.guess_type(path)[0] or "application/octet-stream"
        self.files[path] = {**self._seal(path, data), "t": with_charset(kind), **more}

    def add_file(self, path, file, **more):
        stat = file.stat()
        mark = f"{vault.mark()}|{stat.st_size}|{stat.st_mtime_ns}"
        known = self.facts.get(path)
        if not known or known[0] != mark or not (CACHE / Path(known[1]["b"]).name).exists():
            known = [mark, self._seal(path, file.read_bytes())]
        self.kept[path] = known
        kind = mimetypes.guess_type(path)[0] or "application/octet-stream"
        self.files[path] = {**known[1], "t": with_charset(kind), **more}

    def finish(self):
        FACTS.write_text(json.dumps(self.kept))
        used = {Path(entry["b"]).name for entry in self.files.values()}
        for copy in CACHE.iterdir():
            if copy.name not in used:
                copy.unlink()


def with_charset(kind):
    return f"{kind}; charset=utf-8" if kind.startswith("text/") or kind == "application/json" else kind


def zipped(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, file in files:  # a fixed date, so the same contents give the same file
            archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), file.read_bytes(), zipfile.ZIP_DEFLATED)
    return out.getvalue()


def data_zip():
    return zipped((p.relative_to(DATA_DIR).as_posix(), p) for p in sorted(DATA_DIR.rglob("*")) if p.suffix in (".json", ".html"))


def code_zip():
    files = [f for name in CODE for f in ([BASE_DIR / name] if (BASE_DIR / name).is_file() else sorted((BASE_DIR / name).rglob("*")))]
    files += [*sorted((STATIC_DIR / "js").rglob("*.js")), STATIC_DIR / "all/list.json"]
    return zipped((f.relative_to(BASE_DIR).as_posix(), f) for f in files if f.is_file() and "__pycache__" not in f.parts)


def ratios():
    """The browser's copy of the app does not have the pictures, but has to know their shapes."""
    from extra_utils.media import DRAWINGS, IMAGES, image_shape
    return {p.relative_to(MEDIA_DIR).as_posix(): image_shape(p.relative_to(MEDIA_DIR).as_posix())
            for p in sorted(MEDIA_DIR.rglob("*")) if p.suffix.lower() in IMAGES | DRAWINGS}


def owner_pages(app):
    """Every page and API address as the logged-in owner sees it."""
    from freeze import public_addresses
    client = app.test_client()
    for url in public_addresses(app):
        answer = client.get(url, environ_base={"website.owner": True})
        if answer.status_code != 200:
            raise RuntimeError(f"{url} answered {answer.status_code}")
        yield url.lstrip("/"), answer.data, answer.mimetype


def shell_page():
    page = (BASE_DIR / "templates/vault/shell.html").read_text(encoding="utf-8")
    others = " ".join("/".join(os.environ[name].split("/")[:3]) for name in ("GITHUB_API",) if name in os.environ)  # tests
    return page.replace("https://api.github.com", others or "https://api.github.com").encode()


def seal_site(app, private, online):
    """The sealed files and what the website needs beside them: {address: path or contents}."""
    from extra_utils.ids import numbers
    from extra_utils.media import is_original
    from extra_utils.vault import lock
    work = Sealer()
    for path, data, kind in owner_pages(app):
        work.add(path, data, kind, p=1)
    work.add("vault/shell.html", shell_page(), "text/html", x=1)
    work.add("vault/code.zip", code_zip(), x=1)
    work.add("vault/data.zip", data_zip(), x=1)
    work.add("vault/ids.json", json.dumps(numbers()).encode(), x=1)
    work.add("vault/ratios.json", json.dumps(ratios()).encode(), x=1)
    skipped = []
    for folder in (STATIC_DIR, MEDIA_DIR):
        for file in sorted(folder.rglob("*")):
            if not file.is_file():
                continue
            if file.stat().st_size > MAX_FILE_BYTES:
                skipped.append(file.relative_to(folder).as_posix())
            else:
                path = file.relative_to(folder).as_posix()
                work.add_file(path, file, **({"x": 1} if is_original(path) else {}))
    if PRIVATE_DIR.exists():
        for file in sorted(PRIVATE_DIR.iterdir()):
            if file.stat().st_size <= MAX_FILE_BYTES:
                work.add_file(f"private/{file.name}", file, x=1)
    work.finish()
    # A public website has its files unencrypted; only what the owner needs and the original pictures stay sealed.
    out = {entry["b"]: CACHE / Path(entry["b"]).name for entry in work.files.values()
           if private or entry.get("p") or entry.get("x")}
    index = {"v": time.time_ns() // 1_000_000, "open": not private, **online, "repo": PAGES_REPOSITORY, "branch": PAGES_BRANCH,
             **{key: os.environ[name] for key, name in (("api", "GITHUB_API"), ("raw", "GITHUB_RAW")) if name in os.environ},
             "files": work.files}
    out["vault/index.bin"] = seal_list(index)
    out["vault/lock.json"] = json.dumps(lock()).encode()
    return out, index, skipped


# --- changes that were made on github.io

def online(show):
    """The list of files on GitHub, or None. `show` returns the contents of a file there."""
    data = show("vault/index.bin")
    if not data or not vault.ready():
        return None
    from cryptography.exceptions import InvalidTag
    try:
        return open_list(data)
    except InvalidTag:  # another key: published before the vault was made anew here
        return None


def take_over(index, show):
    """Bring the contents that were edited on github.io to this computer."""
    from extra_utils.backup import make_backup
    from extra_utils.sync import load_data

    def contents(path):
        entry = index["files"][path]
        sealed = show(entry["b"])
        return unseal(entry["b"], entry["n"], sealed) if sealed else show(path)

    for path in index["files"]:
        entry = index["files"][path]
        if entry.get("p") or path.startswith(("vault/", "all/", "small/")) or (STATIC_DIR / path).exists():
            continue
        target = BASE_DIR / path if path.startswith("private/") else MEDIA_DIR / path
        if not target.exists() and target.resolve().is_relative_to(BASE_DIR):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(contents(path))
    make_backup()
    archive = zipfile.ZipFile(io.BytesIO(contents("vault/data.zip")))
    names = set(archive.namelist())
    for old in DATA_DIR.rglob("*"):
        if old.is_file() and old.relative_to(DATA_DIR).as_posix() not in names:
            old.unlink()
    archive.extractall(DATA_DIR)
    lock = show("vault/lock.json")
    if lock:
        vault.take_lock(json.loads(lock))
    load_data()
