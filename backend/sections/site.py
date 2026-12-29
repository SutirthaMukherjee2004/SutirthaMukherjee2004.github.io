from extra_utils.sidebars import SECTIONS
from models import NavItem, SidebarLink, Translation

from .base import Field, Section


class Navigation(Section):
    key = "nav-items"
    title = "Navigation bar"
    singular = "Menu entry"
    icon = "bi-list"
    description = "The top bar and the side drawer of every page."
    model = NavItem
    scope = "parent_id"
    scope_label = "Menu"
    columns = ["label", "href"]
    fields = [
        Field("label", "Text", required=True),
        Field("href", "Page", required=True, help="For example research/research_axion.html"),
    ]

    merge_note = "In the top bar, the second entry and its drop-down go below the first one."

    def merged(self, row, other):
        return ({}, []) if row.parent_id is None else super().merged(row, other)

    def before_merge(self, row, other):
        if row.parent_id is None:
            entries = [NavItem(label=other.label, href=other.href), *other.children]
            known = {child.href for child in row.children}
            for entry in entries:
                if entry.href not in known:
                    known.add(entry.href)
                    row.children.append(NavItem(label=entry.label, href=entry.href, position=len(row.children)))

    def scopes(self):
        return [(None, "Top bar")] + [(n.id, f"{n.label} drop-down") for n in NavItem.tree()]


class SidebarLinks(Section):
    key = "sidebar-links"
    title = "Page sidebars"
    singular = "Sidebar link"
    icon = "bi-layout-sidebar"
    description = "The menu on the left of every page. Research also lists all projects by itself."
    model = SidebarLink
    scope = "section"
    scope_label = "Sidebar"
    columns = ["label", "href"]
    fields = [Field("label", "Text", required=True), Field("href", "Page", required=True)]

    def scopes(self):
        return [(name, name.title()) for name in SECTIONS]


class Translations(Section):
    key = "translation-entries"
    title = "Translations"
    singular = "Translation"
    icon = "bi-translate"
    description = "Hindi and Bengali. A block is found by its key; short lines are found by their English text."
    model = Translation
    scope = "lang"
    scope_label = "Language"
    columns = ["kind", "key", "value"]
    fields = [
        Field("kind", "Kind", "select", required=True, choices=[("html", "Block"), ("text", "Short line")]),
        Field("key", "Key or English text", "textarea", required=True),
        Field("value", "Translation", "html", required=True),
    ]

    def scopes(self):
        return [("hi", "Hindi"), ("bn", "Bengali")]


SITE = [Navigation(), SidebarLinks(), Translations()]
