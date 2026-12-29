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
        return db.session.get(Setting, key).value
