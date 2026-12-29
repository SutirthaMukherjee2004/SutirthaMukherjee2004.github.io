"""The numbers of rows, carried over to the owner's browser.

A page names the rows it shows by number ("edit item 12"). The copy of the app in the browser builds its database from
data/, where rows have no numbers, so it gets them from here: a page made before it started still means the same rows.
"""
from models import (Artwork, Education, Experience, FeatureCard, Figure, GalleryItem, GraphNode, Interest, LectureNote, NavItem,
                    NewsItem, Page, Publication, PublicationFigure, SidebarLink, SocialLink, Talk, TalkFigure, Topic, Translation, db)

MODELS = [Artwork, Education, Experience, FeatureCard, GalleryItem, GraphNode, Interest, LectureNote, NewsItem, Page, Publication,
          SidebarLink, SocialLink, Talk, Topic, Translation, NavItem, Figure, PublicationFigure, TalkFigure]
GROUPS = {GalleryItem: ("kind",), GraphNode: ("graph",), SidebarLink: ("section",), Translation: ("lang", "kind")}
PARENTS = {NavItem: ("parent_id", NavItem), Figure: ("topic_id", Topic), PublicationFigure: ("publication_id", Publication),
           TalkFigure: ("talk_id", Talk)}


def numbers():
    """{table: {place in its list: number}}"""
    found = {}
    for model in MODELS:
        column, parent = PARENTS.get(model, (None, None))
        parents = {}
        if parent:
            parents = {row.id: rank for rank, row in enumerate(parent.ordered(**({"parent_id": None} if parent is model else {})))}
        counts, places = {}, {}
        for row in model.ordered():
            group = parents.get(getattr(row, column), "top") if column else "/".join(str(getattr(row, name)) for name in GROUPS.get(model, ()))
            counts[group] = counts.get(group, -1) + 1
            places[f"{group}:{counts[group]}"] = row.id
        found[model.__tablename__] = places
    return found


def renumber(wanted):
    """Give every row the number it has in `wanted`."""
    changes = {}
    for table, places in numbers().items():
        there = wanted.get(table, {})
        if places.keys() == there.keys():
            changes[table] = {number: there[place] for place, number in places.items() if there[place] != number}
    columns = [(model.__tablename__, "id", model.__tablename__) for model in MODELS]
    columns += [(model.__tablename__, column, parent.__tablename__) for model, (column, parent) in PARENTS.items()]
    for table, column, source in columns:
        if changes.get(source):  # by way of negative numbers, so that two rows never have the same one
            db.session.execute(db.text(f'UPDATE "{table}" SET "{column}" = -:new WHERE "{column}" = :old'),
                               [{"old": old, "new": new} for old, new in changes[source].items()])
            db.session.execute(db.text(f'UPDATE "{table}" SET "{column}" = -"{column}" WHERE "{column}" < 0'))
    db.session.commit()
