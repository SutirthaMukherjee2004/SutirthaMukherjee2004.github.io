from . import db
from .record import Record


class Page(Record):
    """One public URL: its template, metadata, stylesheets and scripts."""

    __tablename__ = "page"
    url = db.Column(db.String(120), unique=True, nullable=False)
    template = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)
    ld_description = db.Column(db.Text)
    topic = db.Column(db.String(60))
    robots = db.Column(db.String(200))
    footer = db.Column(db.Text)
    content = db.Column(db.String(60))
    styles = db.Column(db.JSON(none_as_null=True))
    scripts = db.Column(db.JSON(none_as_null=True))
    api = db.Column(db.JSON(none_as_null=True))

    FIELDS = {k: k for k in ("url", "template", "description", "ld_description", "topic", "robots",
                             "footer", "content", "styles", "scripts", "api")}

    @staticmethod
    def get(url):
        return Page.query.filter_by(url=url).first()

    @property
    def root(self):
        """Relative path from this page back to the site root."""
        return "../" * self.url.count("/")


class NavItem(Record):
    __tablename__ = "nav_item"
    label = db.Column(db.String(80), nullable=False)
    href = db.Column(db.String(120), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey("nav_item.id"))
    children = db.relationship("NavItem", order_by="NavItem.position", cascade="all, delete-orphan")

    FIELDS = {"label": "label", "href": "href"}

    @staticmethod
    def tree():
        return NavItem.ordered(parent_id=None)

    def to_dict(self):
        data = super().to_dict()
        if self.children:
            data["children"] = [child.to_dict() for child in self.children]
        return data


class SidebarLink(Record):
    """An entry of a section's sidebar, see extra_utils/sidebars.py."""

    __tablename__ = "sidebar_link"
    section = db.Column(db.String(30), nullable=False)
    label = db.Column(db.String(80), nullable=False)
    href = db.Column(db.String(120), nullable=False)

    FIELDS = {"label": "label", "href": "href"}


class ContentBlock(Record):
    """Prose that can be edited on the page with #edit or in the admin."""

    __tablename__ = "content_block"
    __table_args__ = (db.UniqueConstraint("page_key", "block_key"),)
    page_key = db.Column(db.String(60), nullable=False)
    block_key = db.Column(db.String(60), nullable=False)
    html = db.Column(db.Text, nullable=False)

    @staticmethod
    def keys():
        return [k for (k,) in db.session.query(ContentBlock.page_key).distinct().order_by(ContentBlock.page_key)]

    @staticmethod
    def for_page(key):
        return {b.block_key: b.html for b in ContentBlock.ordered(page_key=key)}

    @staticmethod
    def get(page_key, block_key):
        return ContentBlock.query.filter_by(page_key=page_key, block_key=block_key).first()
