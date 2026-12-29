from datetime import date

from models import ContentBlock, Experience, FeatureCard, NavItem, Page, Setting, SidebarLink, db

RESEARCH_PAGE = "research.html"


def _description(title):
    return f"{title}: research by {Setting.get('title')}."


def add_topic_page(topic):
    """Give a new research project its page, its menu entry and its sitemap line."""
    url = f"research/{topic.page}"
    db.session.add(Page(url=url, template="research/topic.html", topic=topic.slug,
                        description=_description(topic.title),
                        position=Page.next_position()))
    menu = _research_menu()
    if menu:
        menu.children.append(NavItem(label=topic.title, href=url,
                                     position=NavItem.next_position(parent_id=menu.id)))
    entry = {"path": url, "lastmod": date.today().isoformat(), "priority": "0.8", "public": False}
    db.session.get(Setting, "sitemap").value = Setting.get("sitemap") + [entry]


def rename_topic_page(topic, old_title):
    url = f"research/{topic.page}"
    page, menu = Page.get(url), _research_menu()
    if page and page.description == _description(old_title):
        page.description = _description(topic.title)
    for child in menu.children if menu else []:
        if child.href == url:
            child.label = topic.title


def rename_owner(old, new):
    """The name also stands in page descriptions and footers."""
    for page in Page.ordered():
        for field in ("description", "ld_description", "footer"):
            text = getattr(page, field)
            if text:
                setattr(page, field, text.replace(old, new))
    for block in ContentBlock.ordered(page_key="site"):
        block.html = block.html.replace(old, new)


def remove_topic_page(topic):
    url = f"research/{topic.page}"
    Page.query.filter_by(url=url).delete()
    menu = _research_menu()
    if menu:
        menu.children = [child for child in menu.children if child.href != url]
    db.session.get(Setting, "sitemap").value = [e for e in Setting.get("sitemap") if e["path"] != url]


def redirect_links(old, new):
    """Links to a page that is gone lead to the one it was merged into."""
    for model in (Experience, FeatureCard, SidebarLink, NavItem):
        for row in model.query.filter_by(href=old):
            if model is not NavItem or not row.parent_id:  # drop-down entries go away with their page
                row.href = new
    for block in ContentBlock.query.filter(ContentBlock.html.contains(old.rsplit("/", 1)[1])):
        block.html = block.html.replace(old.rsplit("/", 1)[1], new.rsplit("/", 1)[1])


def _research_menu():
    return NavItem.query.filter_by(href=RESEARCH_PAGE, parent_id=None).first()
