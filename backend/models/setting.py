from . import db


class Setting(db.Model):
    """Site-wide values: titles, notes, counters, private mode, stylesheet bundles."""

    __tablename__ = "setting"
    key = db.Column(db.String(60), primary_key=True)
    value = db.Column(db.JSON)
    position = db.Column(db.Integer, nullable=False, default=0)

    @staticmethod
    def all():
        return {s.key: s.value for s in Setting.query.order_by(Setting.position)}

    @staticmethod
    def get(key):
        """An unknown key is an error, so that a missing "private" can never open the site."""
        return db.session.get(Setting, key).value

    @staticmethod
    def undo_list():
        """Merges and deletions that can be taken back; a database from before this list has no row for it."""
        row = db.session.get(Setting, "undo")
        return (row.value if row else None) or []
