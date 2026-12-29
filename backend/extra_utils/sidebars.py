"""Which sidebar a page shows. Every page except the home page belongs to one of these sections."""
from models import NavItem, SidebarLink, Topic

# section: its overview page, which also gives the section its name in the navigation bar
SECTIONS = {"research": "research.html", "comics": "comics.html", "academics": "teaching.html", "about": "vita.html"}
UNLISTED = {"private.html": "academics"}  # shows the sidebar without being in it


def page_sidebar(url):
    for section, overview in SECTIONS.items():
        links = [{"label": link.label, "href": link.href} for link in SidebarLink.ordered(section=section)]
        if section == "research":  # follows the projects by itself
            links = [{"label": t.title, "href": f"research/{t.page}"} for t in Topic.ordered()] + links
        if url == overview or url in (link["href"] for link in links) or UNLISTED.get(url) == section:
            menu = NavItem.query.filter_by(href=overview, parent_id=None).first()
            return {"title": menu.label if menu else section.title(), "href": overview, "links": links, "section": section}
    return None
