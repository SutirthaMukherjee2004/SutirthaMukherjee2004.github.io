from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from .user import User
from .setting import Setting
from .page import Page, NavItem, SidebarLink, ContentBlock
from .profile import Education, FeatureCard, Interest, SocialLink
from .experience import Experience
from .publication import Publication, PublicationFigure
from .talk import Talk, TalkFigure
from .research import Topic, Figure
from .work import LABELS
from .journey import GraphNode, GraphLink
from .gallery import Artwork, GalleryItem
from .news import NewsItem
from .note import LectureNote
from .translation import Translation
