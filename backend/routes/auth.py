import re
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from extra_utils import vault
from extra_utils.accounts import PASSWORD_FILE, authenticate, change_password, find_user, owner_email
from extra_utils.publish import publish_soon
from models import User, db

auth = Blueprint("auth", __name__)
LEAST = 10  # characters: the locked key is public, so the password must be too long to be guessed by trying


def current_user():
    if request.environ.get("website.owner"):  # set by this program itself, never by a visitor: see extra_utils/sealed.py
        return User.query.filter_by(role="admin").first()
    return db.session.get(User, session["user_id"]) if session.get("user_id") else None


def open_vault_with(password, changed=False):
    """The log in on the live website takes the same password."""
    if vault.remember(password, changed):
        publish_soon()


def local_path(url):
    """An address on this website, or None: never redirect to another site."""
    return url if url and re.fullmatch(r"/(?![/\\])[\w./-]*", url) else None


def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user or user.role not in roles:
                session.clear()
                flash("Please login to continue", "warning")
                return redirect(url_for("auth.login"))
            return f(*args, **kwargs)
        return wrapper
    return decorator


def start_session(user):
    session.clear()
    session.permanent = True  # keeps to PERMANENT_SESSION_LIFETIME
    session["user_id"] = user.id
    session["role"] = user.role


@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = authenticate(owner_email(), request.form.get("password"), request.remote_addr)
        if user:
            start_session(user)
            open_vault_with(request.form["password"])
            return redirect(local_path(request.args.get("next")) or "/")
        flash("Wrong password", "danger")
    elif current_user():
        return redirect("/")
    return render_template("admin/login.html")


@auth.route("/login.html")
@auth.route("/404.html")
def closed():
    """The log in of the website on GitHub Pages; here it is an ordinary form."""
    if not request.environ.get("website.frozen"):
        abort(404) if request.path == "/404.html" else None
        return redirect(url_for("auth.login"))
    return render_template("vault/closed.html" if vault.ready() else "private.html", now=request.path == "/login.html")


@auth.route("/setup/<key>", methods=["GET", "POST"])
def setup(key):
    """The first visit: the generated password is the key, and is replaced by your own."""
    user = authenticate(owner_email(), key, request.remote_addr) if PASSWORD_FILE.exists() else None
    if not user:
        flash("This link has been used already. Please log in.", "warning")
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        password = request.form.get("password", "")
        if len(password) < LEAST:
            flash(f"The password needs at least {LEAST} characters", "danger")
        elif password != request.form.get("again"):
            flash("The two passwords are not the same", "danger")
        else:
            change_password(user, password)
            open_vault_with(password, changed=True)
            start_session(user)
            return redirect("/")
    return render_template("admin/login.html", setup=True)


@auth.route("/account", methods=["GET", "POST"])
@role_required("admin")
def account():
    user = current_user()
    if request.method == "POST":
        new = request.form.get("new_password", "")
        if not find_user(user.email, request.form.get("password")):
            flash("The current password is wrong", "danger")
        elif len(new) < LEAST:
            flash(f"The new password needs at least {LEAST} characters", "danger")
        else:
            change_password(user, new)
            open_vault_with(new, changed=True)
            flash("Password changed", "success")
            return redirect(url_for("admin.saved"))
    return render_template("admin/account.html")


@auth.route("/logout")
def logout():
    session.clear()
    return redirect("/")
