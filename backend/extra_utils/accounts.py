import os
import secrets
import time

from werkzeug.security import check_password_hash, generate_password_hash

from config import BROWSER, INSTANCE_DIR
from models import User, db

MAX_FAILURES, LOCK_SECONDS = 10, 15 * 60
_failures = {}  # address -> times of recent wrong passwords

PASSWORD_FILE = INSTANCE_DIR / "admin_password.txt"


class RealAddress:
    """Behind a web server's proxy every visitor has the proxy's address, and one stranger's wrong
    passwords would lock out the owner. The proxy names the real address in X-Real-IP."""

    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        environ["REMOTE_ADDR"] = environ.get("HTTP_X_REAL_IP") or environ.get("REMOTE_ADDR", "")
        return self.app(environ, start_response)


def create_admin():
    """Make the first account. Without ADMIN_PASSWORD a random one is written to instance/."""
    if User.query.first():
        return
    if BROWSER:  # the log in was done before, by the browser
        db.session.add(User(email="admin", password="-", role="admin"))
        db.session.commit()
        return
    email = os.environ.get("ADMIN_EMAIL", "admin@localhost").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        password = secrets.token_urlsafe(9)
        PASSWORD_FILE.touch(mode=0o600)
        PASSWORD_FILE.write_text(f"{email}\n{password}\n")
        print(f"\n  Choose your password at  /setup/{password}\n")
    db.session.add(User(email=email, password=generate_password_hash(password), role="admin"))
    db.session.commit()


def owner_email():
    """There is one owner, so the login form only asks for the password."""
    return User.query.filter_by(role="admin").order_by(User.id).first().email


def find_user(email, password):
    user = User.query.filter_by(email=(email or "").strip().lower()).first()
    return user if user and check_password_hash(user.password, password or "") else None


def authenticate(email, password, address):
    """Like find_user, but an address is locked out after too many wrong passwords."""
    recent = [t for t in _failures.get(address, []) if time.monotonic() - t < LOCK_SECONDS]
    if len(recent) >= MAX_FAILURES:
        return None
    user = find_user(email, password)
    _failures[address] = [] if user else [*recent, time.monotonic()]
    return user


def change_password(user, password):
    user.password = generate_password_hash(password)
    db.session.commit()
    PASSWORD_FILE.unlink(missing_ok=True)
