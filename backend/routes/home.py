from flask import Blueprint

from extra_utils.sync import profile_dict
from extra_utils.stats import publication_stats
from models import Education, Experience, FeatureCard, Interest, Publication, SocialLink, Topic

from .utils import render_page

home = Blueprint("home", __name__)


@home.route("/")
@home.route("/index.html")
def index():
    pubs = Publication.ordered()
    return render_page("index.html", profile=profile_dict(), interests=Interest.ordered(),
                       education=Education.ordered(), social=SocialLink.ordered(), features=FeatureCard.ordered(), experience=Experience.ordered(), topics=Topic.ordered(),
                       categories=Topic.CATEGORIES, publications=pubs, stats=publication_stats(pubs))
