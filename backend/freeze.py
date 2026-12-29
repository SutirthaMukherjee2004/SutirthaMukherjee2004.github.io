"""Write the website to dist/ as plain files, for GitHub Pages.

    python freeze.py

Pages, the read-only part of the API and the files in static/ and media/ keep the addresses they have in
Flask. For the owner the whole website is there a second time, encrypted, with its log in and its editor:
extra_utils/sealed.py. While the website is private, everybody else gets "Access denied" and nothing more.
"""
import os
import shutil

from config import DIST_DIR, MAX_FILE_BYTES, MEDIA_DIR, STATIC_DIR


def public_addresses(app):
    from models import Page
    from routes.api import public_urls
    with app.app_context():
        return [f"/{page.url}" for page in Page.ordered()] + ["/robots.txt", "/sitemap.xml"] + public_urls()


def visitor_pages(app, private):
    """{address: contents} of everything Flask makes for visitors."""
    from extra_utils import vault
    from models import Page
    urls = public_addresses(app)
    with app.app_context():
        if private:
            urls = [f"/{page.url}" for page in Page.ordered()] + ["/robots.txt", "/sitemap.xml"]
        if vault.ready():
            urls.append("/login.html")
    if private:
        urls.append("/404.html")
    client, pages = app.test_client(), {}
    for url in urls:
        response = client.get(url, environ_base={"website.frozen": True})
        if response.status_code != 200:
            raise RuntimeError(f"{url} answered {response.status_code}")
        pages[url.lstrip("/")] = response.data
    return pages


def open_files():
    """What stays readable while the website is private."""
    from extra_utils import vault
    from extra_utils.sealed import OPEN_FILES
    from models import Setting
    files = {name: MEDIA_DIR / name for name in Setting.get("public_when_private")}
    files.update({path.name: path for path in MEDIA_DIR.glob("google*.html")})
    if vault.ready():
        files.update({name: STATIC_DIR / name for name in OPEN_FILES})
    return files


def freeze(app, dist=DIST_DIR, online=None):
    from extra_utils import bundles, vault
    from extra_utils.media import is_original
    from extra_utils.public_code import public_code
    from extra_utils.sealed import seal_site
    from models import Setting

    if dist.exists():
        shutil.rmtree(dist)
    skipped, sealed, index = [], {}, None
    with app.app_context():
        bundles.make()
        private = Setting.get("private")
    pages = visitor_pages(app, private)  # this also makes the small pictures that are still missing
    with app.app_context():
        if private:
            files = open_files()
        else:
            files = {path.relative_to(folder).as_posix(): path
                     for folder in (MEDIA_DIR, STATIC_DIR) for path in folder.rglob("*")
                     if path.is_file() and not is_original(path.relative_to(folder).as_posix())}
            for name in [name for name, path in files.items() if path.stat().st_size > MAX_FILE_BYTES]:
                del files[name]
                skipped.append(name)
        if vault.ready():
            sealed, index, skipped = seal_site(app, private, online or {})

    for name, contents in {**files, **sealed, **pages, **public_code(), ".nojekyll": b""}.items():
        if isinstance(contents, bytes):
            write(dist / name, contents)
        else:
            link(contents, dist / name)
    freeze.index = index  # publish.py remembers its version
    return len(pages), len(files) + len(sealed), skipped


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def link(source, target):
    """Hard links make this instant and cost no space; copy where they are not possible."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


if __name__ == "__main__":
    from app import app

    pages, media, skipped = freeze(app)
    print(f"dist/: {pages} pages and API files, {media} other files")
    for name in skipped:
        print(f"  left out, too large for GitHub: {name}")
