from . import db
from .record import Record


class Translation(Record):
    """kind 'html' is looked up by block key, kind 'text' by the original English text."""

    __tablename__ = "translation"
    lang = db.Column(db.String(5), nullable=False)
    kind = db.Column(db.String(5), nullable=False)
    key = db.Column(db.Text, nullable=False)
    value = db.Column(db.Text, nullable=False)
    FIELDS = {"kind": "kind", "key": "key", "value": "value"}

    @staticmethod
    def languages():
        return [lang for (lang,) in db.session.query(Translation.lang).distinct().order_by(Translation.lang)]

    @staticmethod
    def for_language(lang):
        return {kind: {t.key: t.value for t in Translation.ordered(lang=lang, kind=kind)} for kind in ("html", "text")}
