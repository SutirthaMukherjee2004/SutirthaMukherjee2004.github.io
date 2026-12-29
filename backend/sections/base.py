import re
import unicodedata
from urllib.parse import unquote

from config import MEDIA_DIR
from extra_utils.media import MediaError
from models import db


class ValidationError(Exception):
    pass


class Field:
    """One form input / JSON key. `kind` is text, textarea, html, number, checkbox, select or file."""

    def __init__(self, name, label, kind="text", required=False, help="", choices=None, options=None, store=None,
                 base="", folder=MEDIA_DIR, joins=None):
        self.name = name
        self.label = label
        self.kind = kind
        self.required = required
        self.help = help
        self._choices = choices
        self.options = options  # suggestions for a free-text input
        self.store = store      # for files: the function in extra_utils.media that takes the upload
        self.base = base        # for files: stored paths are relative to this folder of media/
        self.folder = folder
        # What stands between two texts when two entries are merged. Without it the first text stays alone.
        self.joins = joins if joins is not None or required else {"textarea": "\n\n", "html": "\n"}.get(kind)

    @property
    def choices(self):
        return self._choices() if callable(self._choices) else self._choices or []

    def clean(self, value):
        """Convert a submitted value, or raise ValidationError. Blank becomes None."""
        if self.kind == "checkbox":
            return value in (True, "1", "on", "true") or None
        if isinstance(value, str):
            value = value.replace("\r\n", "\n")
            if self.kind != "html":
                value = value.strip()
        if value is None or value == "":
            if self.required:
                raise ValidationError(f"{self.label} is required")
            return None
        if self.kind == "number":
            try:
                return int(value)
            except (TypeError, ValueError):
                raise ValidationError(f"{self.label} must be a whole number") from None
        if not isinstance(value, str):
            raise ValidationError(f"{self.label} must be text")
        if self.name in ("href", "code", "doi", "ads", "cite") and re.match(r"\s*(javascript|data|vbscript):", value, re.I):
            raise ValidationError(f"{self.label}: this is not the address of a page")
        if self.kind == "select" and value not in [str(choice) for choice, _ in self.choices]:
            raise ValidationError(f"{self.label}: '{value}' is not one of the choices")
        if self.kind == "file" and "://" not in value:
            path = (self.folder / self.base / unquote(value)).resolve()
            if not (path.is_relative_to(self.folder) and path.is_file()):
                raise ValidationError(f"{self.label}: there is no file {value}")
        return value

    def take_upload(self, upload):
        """Store a file and return the values of every field that follows from it."""
        try:
            made = self.store(upload)
        except MediaError as error:
            raise ValidationError(f"{self.label}: {error}") from error
        return {self.name: made.pop("path"), **made}


class Section:
    """A list of rows of one model that can be created, edited, reordered and deleted."""

    # Set on sections whose rows live inside something else (figures of a project, one graph of several, ...).
    scope = None         # column name
    scope_label = ""

    key = title = singular = icon = description = ""
    model = None
    fields = []
    columns = []         # JSON keys shown in the admin table
    newest_first = False
    private = False      # True: only the owner may read it, also through the API
    quick_add = False    # in the "Add" menu on the website
    merge_note = ""      # what merging two of them does, when it is more than adding up their texts
    pages = ["index.html"]  # where the rows are shown

    def urls(self, row):
        return self.pages

    def scopes(self):
        """(value, label) pairs the scope column can take."""
        return []

    def scope_filter(self, value):
        """Turn a scope value from a URL or JSON body into a column filter."""
        if not self.scope:
            return {}
        by_text = {str(v if v is not None else ""): v for v, _ in self.scopes()}
        if str(value if value is not None else "") not in by_text:
            raise ValidationError(f"Unknown {self.scope_label.lower() or self.scope}: {value}")
        return {self.scope: by_text[str(value if value is not None else "")]}

    def rows(self, **filters):
        return self.model.ordered(**filters)

    def public(self, row):
        data = row.to_public()
        return {**data, self.scope: getattr(row, self.scope)} if self.scope else data

    def value(self, row, name):
        """A field's current value, for showing it in a form or table."""
        data = row.to_dict()
        return data[name] if name in data else getattr(row, name, None)

    def clean(self, raw, partial=False):
        return {f.name: f.clean(raw.get(f.name)) for f in self.fields if not partial or f.name in raw}

    def apply(self, row, values):
        """Write cleaned values; blanks fall back to the column's default."""
        columns = self.model.__table__.columns
        values = dict(values)
        for name, value in values.items():
            column = columns.get(self.model.FIELDS.get(name, name))
            if value is None and column is not None and column.default is not None and column.default.is_scalar:
                values[name] = column.default.arg
        row.update(values)

    def create(self, values, scope_value=None):
        filters = self.scope_filter(scope_value)
        row = self.model(**filters)
        self.before_create(row, values)
        self.apply(row, values)
        if self.newest_first:
            for other in self.rows(**filters):
                other.position += 1
            row.position = 0
        else:
            row.position = self.model.next_position(**filters)
        db.session.add(row)
        db.session.flush()
        self.after_create(row)
        return row

    def delete(self, row):
        self.before_delete(row)
        db.session.delete(row)

    def move(self, row, step):
        filters = {self.scope: getattr(row, self.scope)} if self.scope else {}
        rows = self.rows(**filters)
        old = rows.index(row)
        new = max(0, min(len(rows) - 1, old + step))
        rows.insert(new, rows.pop(old))
        for position, item in enumerate(rows):
            item.position = position
        self.arranged(rows)

    def arranged(self, rows):
        """The rows have a new order: what shows the same things elsewhere has to follow."""

    def arrange(self, chosen):
        """Put these rows into the given order; rows that are not among them keep their places."""
        filters = {self.scope: getattr(chosen[0], self.scope)} if self.scope else {}
        rows = self.rows(**filters)
        if len({row.id for row in chosen}) != len(chosen) or any(row not in rows for row in chosen):
            raise ValidationError("These do not belong to one list")
        places = [number for number, row in enumerate(rows) if row in chosen]
        for place, row in zip(places, chosen):
            rows[place] = row
        for position, row in enumerate(rows):
            row.position = position
        self.arranged(rows)

    def partners(self, row):
        """The rows this one can be merged with."""
        filters = {self.scope: getattr(row, self.scope)} if self.scope else {}
        return [other for other in self.rows(**filters) if other is not row]

    def mark(self, row):
        """Finds a merged row again when its number has changed."""
        column = next((c for c in ("slug", "src", "href", "title", "name", "key", "label", "text")
                      if c in self.model.__table__.columns), None)
        return column and f"{self.key}|{column}|{getattr(row, column)}"

    def name(self, row):
        """How a list of choices calls a row."""
        return " · ".join(str(value) for value in (self.value(row, name) for name in self.columns[:2]) if value)

    def merged(self, row, other):
        """What `row` gets when `other` is merged into it: ({field: value}, [(field, value) that is left out])."""
        values, lost = {}, []
        for field in self.fields:
            mine, its = self.value(row, field.name), self.value(other, field.name)
            if its in (None, "") or its == mine:
                continue
            if mine in (None, ""):
                values[field.name] = its
            elif not field.joins:
                lost.append((field.label, its))
            elif words(its) not in words(mine):
                values[field.name] = f"{mine}{field.joins}{its}"
        return values, lost

    def merge(self, row, other):
        """Make one entry of two: `row` keeps its place, gets everything it does not have yet, and `other` is gone."""
        if other not in self.partners(row):
            raise ValidationError("These two do not belong to one list")
        values = {**self.merged(row, other)[0], **self.joined(row, other)}
        self.before_merge(row, other)
        db.session.flush()
        self.delete(other)
        self.apply(row, values)
        db.session.flush()
        return row

    def joined(self, row, other):
        """What has to be made for the merged row, such as one picture of two: {column: value}."""
        return {}

    def before_merge(self, row, other):
        """Hand over what belongs to the other row: its pictures, its papers, links to it."""

    def pull(self, row):
        """Take pictures and texts out of a new PDF. Returns what was added."""
        return []

    def before_create(self, row, values):
        pass

    def after_create(self, row):
        pass

    def before_delete(self, row):
        pass


def words(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(text))).strip().lower()


def hand_over(row, other):
    """Move the figures of one entry to another, without those it has already."""
    def mark(figure):  # two versions of a paper have the same Figure 1
        return getattr(figure, "label", None) and figure.caption and (figure.label, figure.caption)

    known = {mark(figure) for figure in row.figures} - {None, ""}
    for figure in list(other.figures):
        if mark(figure) not in known:
            other.figures.remove(figure)
            row.figures.append(figure)
            figure.position = len(row.figures)


def slugify(text):
    text = re.sub(r"<[^>]+>|&[a-z]+;", " ", text)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:60].strip("-") or "item"


def unique_slug(model, text):
    base = slug = slugify(text)
    number = 2
    while model.query.filter_by(slug=slug).first():
        slug = f"{base}-{number}"
        number += 1
    return slug
