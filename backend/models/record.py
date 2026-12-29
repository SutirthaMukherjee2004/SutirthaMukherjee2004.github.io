from . import db


class Record(db.Model):
    """Base for ordered content rows.

    FIELDS maps the key used in JSON (API and data/ files) to the column name.
    """

    __abstract__ = True
    FIELDS = {}

    id = db.Column(db.Integer, primary_key=True)
    position = db.Column(db.Integer, nullable=False, default=0)

    @classmethod
    def ordered(cls, **filters):
        return cls.query.filter_by(**filters).order_by(cls.position, cls.id).all()

    @classmethod
    def next_position(cls, **filters):
        rows = cls.ordered(**filters)
        return rows[-1].position + 1 if rows else 0

    def to_dict(self):
        pairs = ((key, getattr(self, column)) for key, column in self.FIELDS.items())
        return {key: value for key, value in pairs if value is not None}

    def to_public(self):
        """The API representation: the row plus an id to address it by."""
        return {"id": self.id, **self.to_dict()}

    def update(self, values):
        for key, column in self.FIELDS.items():
            if key in values:
                setattr(self, column, values[key])

    @classmethod
    def from_dict(cls, values, position=0, **extra):
        row = cls(position=position, **extra)
        row.update(values)
        return row
