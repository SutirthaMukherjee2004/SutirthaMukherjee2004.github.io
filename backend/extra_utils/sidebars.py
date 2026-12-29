"""The menu next to a page. Its links, names and order are those of the drop-down in the bar on top.

There is one order for everything: `one_order()` runs before every save, so the bar, the menu next to the page,
the projects on Research and the tiles on the home page cannot tell different stories.
"""
from models import FeatureCard, NavItem, SidebarLink, Topic

# section: its overview page, which also gives the section its name in the navigation bar
SECTIONS = {"research": "research.html", "comics": "comics.html", "academics": "teaching.html", "about": "vita.html"}
UNLISTED = {"private.html": "academics"}  # shows the sidebar without being in it


def menu_of(section):
    return NavItem.query.filter_by(href=SECTIONS[section], parent_id=None).first()


def page_sidebar(url):
    top = {item.href: (number, item.label) for number, item in enumerate(NavItem.tree())}
    for section, overview in SECTIONS.items():
        menu = menu_of(section)
        links = [{"label": child.label, "href": child.href} for child in menu.children if child.href != overview] if menu else []
        if section == "research":  # a project without an entry in the drop-down, such as Downloads
            links += [{"label": topic.title, "href": topic_address(topic)} for topic in Topic.ordered()
                      if topic_address(topic) not in {link["href"] for link in links}]
        known = {link["href"] for link in links}
        extra = sorted((link for link in SidebarLink.ordered(section=section) if link.href not in known),
                       key=lambda link: top.get(link.href, (len(top), ""))[0])
        links += [{"label": top.get(link.href, (0, link.label))[1], "href": link.href} for link in extra]
        if url == overview or url in (link["href"] for link in links) or UNLISTED.get(url) == section:
            return {"title": menu.label if menu else section.title(), "href": overview, "links": links, "section": section,
                    "menu": menu.id if menu and menu.children else None}
    return None


def follow(rows, order, address=lambda row: row.href):
    """Put the rows whose page is in `order` into that order. The others keep their places."""
    rank = {href: number for number, href in enumerate(order)}
    places = [number for number, row in enumerate(rows) if address(row) in rank]
    for place, row in zip(places, sorted((rows[number] for number in places), key=lambda row: rank[address(row)])):
        rows[place] = row
    for position, row in enumerate(rows):
        if row.position != position:
            row.position = position


def topic_address(topic):
    return f"research/{topic.page}"


def one_order():
    """The drop-down of Research follows the projects, and the tiles on the home page follow the bar."""
    menu = menu_of("research")
    if menu:
        follow(list(menu.children), [topic_address(topic) for topic in Topic.ordered()])
    follow(FeatureCard.ordered(), [item.href for item in NavItem.tree()])
