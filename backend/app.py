import os
from datetime import timedelta

from flask import Flask, request

from config import HOSTED, INSTANCE_DIR, MAX_UPLOAD_BYTES, secret_key
from models import ContentBlock, NavItem, Setting, db
from routes.about import about
from routes.academics import academics
from routes.admin import admin
from routes.api import api_blueprint
from routes.auth import auth, current_user
from routes.comics import comics
from routes.files import files
from routes.home import home
from routes.privacy import privacy
from routes.private import private
from routes.publications import publications
from routes.research import research
from routes.seo import seo
from routes.tools import tools
from extra_utils import vault
from extra_utils.accounts import RealAddress, create_admin
from extra_utils.bundles import page_files
from extra_utils.icons import icon
from extra_utils.export import export
from extra_utils.media import collage_size, for_visitors, image_ratio, movie_pieces
from extra_utils.security import policy, protect
from extra_utils.settings import own_photos
from extra_utils.sidebars import page_sidebar
from extra_utils.small import sizes, slides
from extra_utils.sync import sync
from sections import GROUPS, taken_apart

app = Flask(__name__, static_folder=None, instance_path=str(INSTANCE_DIR))
INSTANCE_DIR.mkdir(exist_ok=True)
app.config.update(
    SECRET_KEY=secret_key(),
    SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///website.db"),
    # The login cookie: signed, unreadable for scripts, not sent by other sites, gone after 12 hours.
    SESSION_COOKIE_NAME="website_admin",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=HOSTED,  # a web server is reached over HTTPS only
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES,
    RESTFUL_JSON={"ensure_ascii": False},
)
if HOSTED:
    app.wsgi_app = RealAddress(app.wsgi_app)
app.jinja_env.trim_blocks = True
app.jinja_env.lstrip_blocks = True
app.jinja_env.globals.update(page_files=page_files, sizes=sizes, slides=slides, page_sidebar=page_sidebar, image_ratio=image_ratio,
                             collage_size=collage_size, movie_pieces=movie_pieces, icon=icon, policy=policy, for_visitors=for_visitors,
                             taken_apart=taken_apart)
db.init_app(app)
app.after_request(protect)

app.register_blueprint(privacy)
app.register_blueprint(files)
app.register_blueprint(home)
app.register_blueprint(research)
app.register_blueprint(publications)
app.register_blueprint(comics)
app.register_blueprint(academics)
app.register_blueprint(private)
app.register_blueprint(about)
app.register_blueprint(tools)
app.register_blueprint(seo)
app.register_blueprint(api_blueprint)
app.register_blueprint(auth)
app.register_blueprint(admin)
app.register_blueprint(export)


@app.context_processor
def inject_site():
    return {
        "owner": current_user(),
        "site": Setting.all(),
        "navigation": NavItem.tree(),
        "words": ContentBlock.for_page("site"),
        "own_photos": own_photos(),
        "groups": GROUPS,
        "hosted": HOSTED,
        "frozen": request.environ.get("website.frozen"),
        "has_vault": vault.ready(),
    }


with app.app_context():
    db.create_all()
    create_admin()
    sync()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
