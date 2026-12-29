import os
import re
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"  # css, js, icons
MEDIA_DIR = BASE_DIR / "media"    # pictures, papers, figures, movies
PRIVATE_DIR = BASE_DIR / "private"  # movies of the private page; published only in encrypted form
DIST_DIR = BASE_DIR / "dist"
INSTANCE_DIR = BASE_DIR / "instance"

API_PREFIX = "/api/v1"

# On a web server (see deploy/): the app itself is the public website, so nothing is sent to GitHub Pages.
HOSTED = os.environ.get("HOSTED") == "1"

# In the owner's browser on github.io (see extra_utils/sealed.py and browser.py).
BROWSER = os.environ.get("BROWSER") == "1"

# The repository GitHub Pages serves, and its branch.
PAGES_REMOTE = os.environ.get("PAGES_REMOTE", "git@github.com:SutirthaMukherjee2004/sutirthamukherjee2004.github.io.git")
PAGES_BRANCH = "main"
PAGES_REPOSITORY = re.sub(r"\.git$", "", re.split(r"github\.com[:/]", PAGES_REMOTE)[-1])

# Kept out of every search engine: robots.txt, page metadata and response headers use this.
IMAGE_SUFFIXES = [".jpg", ".jpeg", ".jfif", ".png", ".webp", ".gif", ".svg", ".avif", ".bmp", ".tif", ".tiff", ".ico"]

# GitHub refuses any single file above this size.
MAX_FILE_BYTES = 100 * 1024 * 1024

# Movies may be uploaded in full size; the website gets a compressed copy.
MAX_UPLOAD_BYTES = 4 * 1024 ** 3


def secret_key():
    """SECRET_KEY from the environment, else a random one kept in instance/ (never in git)."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = INSTANCE_DIR / "secret_key"
    if not path.exists():
        INSTANCE_DIR.mkdir(exist_ok=True)
        path.touch(mode=0o600)
        path.write_text(secrets.token_hex(32))
    return path.read_text()
