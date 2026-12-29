from . import db
from .record import Record


class NewsItem(Record):
    """An entry on the What's New page."""

    __tablename__ = "news_item"
    title = db.Column(db.String(200), nullable=False)
    date = db.Column(db.String(40))
    text = db.Column(db.Text)
    FIELDS = {"title": "title", "date": "date", "text": "text"}
