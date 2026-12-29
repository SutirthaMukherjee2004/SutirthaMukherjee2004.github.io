from . import db
from .record import Record


class GraphNode(Record):
    """A node of the academic graph. `graph` is summary (Home) or an institute (Academics)."""

    __tablename__ = "graph_node"
    GRAPHS = ["institutes", "iiser", "iitm", "tifr"]

    graph = db.Column(db.String(20), nullable=False)
    node_id = db.Column(db.String(60), nullable=False)
    name = db.Column(db.String(160), nullable=False)
    type = db.Column(db.String(30), nullable=False)
    size = db.Column(db.Integer, nullable=False, default=8)
    details = db.Column(db.JSON, default=dict)

    def to_dict(self):
        return {"id": self.node_id, "name": self.name, "type": self.type, "size": self.size, **(self.details or {})}

    def update(self, values):
        values = dict(values)
        for key, column in (("id", "node_id"), ("name", "name"), ("type", "type"), ("size", "size")):
            if key in values:
                setattr(self, column, values.pop(key))
        details = {**(self.details or {}), **values}
        self.details = {k: v for k, v in details.items() if v is not None}


class GraphLink(Record):
    """A hand-written link. Links that follow from a node's level or semester are derived."""

    __tablename__ = "graph_link"
    graph = db.Column(db.String(20), nullable=False)
    source = db.Column(db.String(60), nullable=False)
    target = db.Column(db.String(60), nullable=False)
    details = db.Column(db.JSON, default=dict)

    def to_dict(self):
        return {"source": self.source, "target": self.target, **(self.details or {})}

    def update(self, values):
        values = dict(values)
        self.source = values.pop("source", self.source)
        self.target = values.pop("target", self.target)
        self.details = values
