"""Send the frozen site to the GitHub Pages repository, on request or after every change."""
import json
import shutil
import subprocess
import threading
from datetime import datetime

from flask import current_app

from config import BROWSER, DIST_DIR, HOSTED, INSTANCE_DIR, PAGES_BRANCH, PAGES_REMOTE
from models import Setting

CHECKOUT = INSTANCE_DIR / "pages.git"
STATUS = INSTANCE_DIR / "publish.json"
WAIT = 5  # seconds; several quick edits go out together

browser_state = {}  # on github.io: what js/vault/shell.js, which saves there, says about it

_lock = threading.Lock()
_timer = None


class PublishError(Exception):
    pass


def git_output(*args):
    DIST_DIR.mkdir(exist_ok=True)
    done = subprocess.run(["git", "--git-dir", str(CHECKOUT), "--work-tree", str(DIST_DIR), *args],
                          cwd=DIST_DIR, capture_output=True)
    if done.returncode:
        lines = (done.stderr or done.stdout).decode().strip().splitlines()
        raise PublishError(lines[-1] if lines else f"git {args[0]} failed")
    return done.stdout


git = git_output


def publish_site():
    """Freeze, commit and push. Returns False when the live site already matches."""
    if HOSTED:
        raise PublishError("this server is the live website, every change is online at once")
    if BROWSER:
        return True  # the page saves after this answer
    with _lock:
        try:
            changed, version = _freeze_and_push()
        except Exception as error:
            _write_status(ok=False, message=str(error))
            raise error if isinstance(error, PublishError) else PublishError(str(error)) from error
        _write_status(ok=True, version=version, private=Setting.get("private"))
        return changed


def _freeze_and_push():
    from freeze import freeze

    _fetch()
    online = _merge()
    version = Setting.get("data_hash")
    freeze(current_app._get_current_object(), online=online)
    git("add", "--all", "--force", ".")
    changes = [name for name in git_output("diff", "--cached", "--name-only", "--no-renames", "HEAD").decode().split("\n") if name]
    if set(changes) <= {"vault/index.bin"}:  # only its time is new
        return False, version
    git("commit", "--quiet", "-m", "Update website")
    git("push", "--quiet", "origin", PAGES_BRANCH)
    if freeze.index:
        _write_status(online=freeze.index["v"])
    return True, version


def show(path):
    """The contents of a file of the live website, or None."""
    try:
        return git_output("show", f"{PAGES_BRANCH}:{path}")
    except PublishError:
        return None


def _merge():
    """Take over what was edited on github.io. Returns what the list of files has to keep, see extra_utils/sealed.py."""
    from extra_utils import sealed
    index = sealed.online(show)
    if not index:
        return {"other": _read_status().get("other")}
    status = _read_status()
    if index["v"] > status.get("online", 0):
        mine = status.get("version") != Setting.get("data_hash")
        sealed.take_over(index, show)
        _write_status(ok=True, online=index["v"], version=Setting.get("data_hash"), private=not index["open"])
        if mine:
            raise PublishError("the website was edited on github.io in the meantime. That version is loaded here now; "
                               "your changes from here are the newest entry under More > Undo")
    same = index["open"] != Setting.get("private")
    other = index["other"] if same else git_output("rev-parse", PAGES_BRANCH).decode().strip()
    return {"other": other, **{key: index[key] for key in ("token", "tokenSize") if key in index}}


def _fetch():
    if not CHECKOUT.exists():
        try:
            git("init", "--quiet")
            git("remote", "add", "origin", PAGES_REMOTE)
        except PublishError:
            shutil.rmtree(CHECKOUT, ignore_errors=True)
            raise
    git("config", "core.compression", "0")  # movies and encrypted files do not get smaller, only slower
    # The history and the old files stay on GitHub; only the names in the last commit are needed here.
    git("fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", PAGES_BRANCH)
    git("update-ref", f"refs/heads/{PAGES_BRANCH}", "FETCH_HEAD")
    git("symbolic-ref", "HEAD", f"refs/heads/{PAGES_BRANCH}")


def publish_soon(always=False):
    """Called after every saved change; does nothing unless automatic publishing is on."""
    global _timer
    if HOSTED or BROWSER or not always and not Setting.get("auto_publish"):
        return
    app = current_app._get_current_object()

    def run():
        with app.app_context():
            try:
                publish_site()
            except PublishError as error:
                app.logger.error("Automatic publishing failed: %s", error)

    if _timer:
        _timer.cancel()
    _timer = threading.Timer(WAIT, run)
    _timer.start()


def _write_status(**status):
    old = _read_status()
    status = {**{k: old[k] for k in ("version", "online", "other", "ok", "private") if k in old}, "time": f"{datetime.now():%d %b %Y, %H:%M}", **status}
    STATUS.write_text(json.dumps(status))


def _read_status():
    return json.loads(STATUS.read_text()) if STATUS.exists() else {}


def publish_status():
    """What the admin shows: is everything online, waiting, or did the last push fail?"""
    if BROWSER:
        return {"auto": True, **browser_state, "private": Setting.get("private")}
    status = _read_status()
    status["pending"] = status.get("version") != Setting.get("data_hash")
    status["auto"] = Setting.get("auto_publish")
    private = Setting.get("private")
    status["turning"] = ("closed" if private else "open") if status["pending"] and status.get("private", private) != private else ""
    status["private"] = private
    status["busy"] = bool(_timer and _timer.is_alive()) or _lock.locked()
    return status
