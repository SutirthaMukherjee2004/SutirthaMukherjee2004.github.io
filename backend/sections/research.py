import html

from extra_utils import media
from extra_utils.site_pages import add_topic_page, redirect_links, remove_topic_page, rename_topic_page
from models import (LABELS, ContentBlock, Figure, LectureNote, NewsItem, Page, Publication, PublicationFigure, Talk, TalkFigure, Topic,
                    db)

from .base import Field, Section, ValidationError, hand_over, unique_slug, words


def label_field(automatic):
    return Field("kind", "Label", "select", choices=[("", f"Automatic: {automatic}"), *((name, name) for name in LABELS)])


def affiliations_field():
    return Field("affiliations", "Affiliations", "textarea", joins="\n",
                 help="One line for each institute: names | institute. For example: A. Caldwell | Max Planck Institute for "
                      "Physics, Garching. Papers that INSPIRE knows get theirs by themselves.")


def project_field():
    return Field("project", "Research project", "select", help="Its page then shows the figures of this one too.",
                 choices=lambda: [("", "None"), *((t.slug, t.title) for t in Topic.ordered())])


def pages_of_project(section, row):
    topic = Topic.query.filter_by(slug=row.project).first() if row.project else None
    return [*section.pages, "research.html", f"research/{topic.page}"] if topic else section.pages


def join_affiliations(mine, its):
    """The lines of both, each institute once."""
    lines = (mine or "").splitlines()
    known = {words(line) for line in lines}
    return "\n".join(lines + [line for line in (its or "").splitlines() if words(line) not in known]) or None


PICTURES_NOTE = "The two pictures become one, next to each other, with both captions."


def join_pictures(first, caption, second, other_caption):
    """One picture of two, and its caption."""
    try:
        image, beside = media.next_to_each_other(first, second)
    except media.MediaError as error:
        raise ValidationError(str(error)) from error
    places = ("Left", "Right") if beside else ("Top", "Bottom")
    captions = [f"{place}: {text}" for place, text in zip(places, (caption, other_caption)) if text]
    return image, "\n\n".join(captions) or None


class Publications(Section):
    key = "publications"
    quick_add = True
    title = "Publications"
    singular = "Publication"
    icon = "bi-journal-text"
    description = "Shown on the home page and on Publication/preprint. The two at the top carry the New badge; paper " \
                  "counts, citations and the histogram are worked out from this list."
    model = Publication
    pages = ["index.html", "publications.html", "teaching/works.html"]
    newest_first = True
    columns = ["title", "year", "venue", "citations"]
    fields = [
        Field("title", "Title", "textarea", required=True),
        label_field("Preprint, or Paper once it has a journal or conference"),
        Field("authors", "Authors", required=True, help='Put your own name in <span class="me">S. Mukherjee</span> '
                                                        "to highlight it."),
        affiliations_field(),
        Field("year", "Year", required=True),
        Field("citations", "Citations", "number"),
        Field("venue", "Journal / venue"),
        Field("pdf", "PDF", "file", store=media.document, help="Upload a file or paste a link."),
        Field("ads", "INSPIRE link"),
        Field("doi", "DOI link"),
        Field("cite", "BibTeX link"),
        Field("arxiv", "arXiv number", help="For example 2612.02490"),
        project_field(),
        Field("abstract", "Abstract", "textarea", help="Formulas go between dollar signs. Leave it empty: it is taken "
                                                       "from the paper, with all figures."),
        Field("listing_title", "Longer title for the Publications page", "textarea", help="Optional.", joins=""),
    ]

    def urls(self, row):
        return pages_of_project(self, row)

    def before_create(self, row, values):
        row.slug = unique_slug(Publication, values["title"])

    def merged(self, row, other):
        """The usual case is a preprint and the same paper in a journal: the journal wins, whichever is kept."""
        values, lost = super().merged(row, other)
        if (row.venue or "").startswith("arXiv") and other.venue and not other.venue.startswith("arXiv"):
            values["venue"] = other.venue
        values["citations"] = max(row.citations or 0, other.citations or 0)
        values["affiliations"] = join_affiliations(row.affiliations, other.affiliations)
        return values, [(name, value) for name, value in lost if name not in ("Citations", "Affiliations")
                        and not (name == "Journal / venue" and values.get("venue"))]

    def before_merge(self, row, other):
        hand_over(row, other)

    def pull(self, row):
        from extra_utils.arxiv import complete  # which itself uses this module
        return complete(row)

    def clean(self, raw, partial=False):
        values = super().clean(raw, partial)
        year = values.get("year")
        if year is not None and not (year.isdigit() and len(year) == 4):
            raise ValidationError("Year must have four digits")
        return values


class PaperFigures(Section):
    key = "paper-figures"
    title = "Figures of papers"
    singular = "Paper figure"
    icon = "bi-file-image"
    description = "The figures shown below each paper on Publication/preprint. The arXiv import fills them in."
    model = PublicationFigure
    pages = ["index.html", "publications.html", "teaching/works.html"]
    scope = "publication_id"
    scope_label = "Paper"
    columns = ["label", "caption", "src"]
    fields = [
        Field("src", "Figure", "file", required=True, store=media.paper_plot, help="A picture or a PDF."),
        Field("label", "Number", help="1, 2, A.1, ..."),
        Field("caption", "Caption", "textarea"),
    ]

    def scopes(self):
        return [(p.id, p.title) for p in Publication.ordered()]

    merge_note = PICTURES_NOTE

    def merged(self, row, other):
        return {}, []

    def joined(self, row, other):
        image, caption = join_pictures(row.src, row.caption, other.src, other.caption)
        return {"src": media.merged_figure(image), "caption": caption, "twin": None}


class Talks(Section):
    key = "talks"
    quick_add = True
    title = "Talks & posters"
    singular = "Talk or poster"
    icon = "bi-easel"
    description = "Shown under Academics > Talks, papers & projects. Upload the PDF: the slides and the plots on them are " \
                  "taken out of it. The PDF itself stays yours; visitors see the slides."
    model = Talk
    pages = ["teaching/works.html"]
    newest_first = True
    columns = ["title", "event", "date"]
    fields = [
        Field("pdf", "PDF of the slides", "file", store=media.talk_pdf, help="Upload it, or paste its address."),
        Field("title", "Title", "textarea", joins="", help="Leave it empty to take it from the first slide."),
        label_field("Presentation/Talk"),
        Field("event", "Event", help="The conference, seminar or institute."),
        Field("date", "Date", help="For example: 5 August 2026"),
        Field("authors", "Authors", help='Empty: only you. Your own name goes in <span class="me">S. Mukherjee</span>.'),
        affiliations_field(),
        Field("link", "Page of the event", help="Optional."),
        project_field(),
        Field("abstract", "Abstract", "textarea"),
    ]

    def urls(self, row):
        return pages_of_project(self, row)

    def before_create(self, row, values):
        from extra_utils.talks import title_from_name
        if not values.get("title"):
            if not values.get("pdf"):
                raise ValidationError("Give a PDF or a title")
            values["title"] = title_from_name(values["pdf"])
        row.slug = unique_slug(Talk, values["title"])

    def apply(self, row, values):
        super().apply(row, {k: v for k, v in values.items() if v or k != "title"})

    def merged(self, row, other):
        values, lost = super().merged(row, other)
        values["affiliations"] = join_affiliations(row.affiliations, other.affiliations)
        return values, lost

    def before_merge(self, row, other):
        hand_over(row, other)

    def pull(self, row):
        from extra_utils.talks import read_talk
        return read_talk(row)


class TalkFigures(PaperFigures):
    key = "talk-figures"
    title = "Slides and plots of talks"
    singular = "Slide or plot"
    description = "The slides have a number, the plots do not."
    model = TalkFigure
    pages = ["teaching/works.html"]
    scope = "talk_id"
    scope_label = "Talk"

    def scopes(self):
        return [(t.id, t.title) for t in Talk.ordered()]


class Research(Section):
    key = "research"
    quick_add = True
    title = "Research projects"
    singular = "Research project"
    icon = "bi-stars"
    description = "A new project gets its own page, a card on Research, a line in Key Projects and a menu entry. " \
                  "A new title is used everywhere; a shorter one for the menu can be set under Navigation bar."
    model = Topic
    pages = ["index.html", "research.html", "teaching/works.html"]
    columns = ["title", "category", "page"]
    fields = [
        Field("title", "Title", required=True),
        Field("category", "Category", "select", required=True, choices=[(c, c) for c in Topic.CATEGORIES]),
        Field("blurb", "One-line description", help="Shown in Key Projects on the home page."),
        Field("summary", "Text", "html", help="The writing on the project's own page."),
        Field("thumb", "Card picture", "file", store=media.figure, base="research",
              help="Optional. Without it the card shows the first figures."),
        Field("auto_captions", "Write captions from the figure file names", "checkbox"),
        Field("collaborators", "Collaborators", "textarea", joins="\n",
              help="One line for each: name | institute. For example: Amogh Srivastav | Indian Institute of Technology Bombay"),
        Field("relevant", "Relevant papers", "textarea", joins="\n",
              help="Papers of others, one line for each: authors (year) | title | journal | arXiv number, DOI or link. "
                   "Your own papers come by themselves: choose this project on their form."),
        Field("diagram", "Diagram", "file", store=media.diagram, base="research",
              help="Optional. An SVG stays sharp at every size; a picture works too. It stands beside the words below."),
        Field("diagram_caption", "Caption of the diagram", "textarea"),
        Field("diagram_text", "Words beside the diagram", "html"),
    ]

    def urls(self, row):
        return [*self.pages, f"research/{row.page}"]

    def before_create(self, row, values):
        row.slug = unique_slug(Topic, values["title"])
        row.page = f"research_{row.slug.replace('-', '_')}.html"

    def after_create(self, row):
        add_topic_page(row)

    def apply(self, row, values):
        old_title = row.title
        super().apply(row, values)
        if old_title and old_title != row.title:
            rename_topic_page(row, old_title)

    def before_delete(self, row):
        for work in row.papers + row.talks:
            work.project = None
        remove_topic_page(row)

    def merged(self, row, other):
        """The text of the other project follows under its own heading, also when that text stands on its page."""
        values, lost = super().merged(row, other)
        values["collaborators"] = join_affiliations(row.collaborators, other.collaborators)
        values["relevant"] = join_affiliations(row.relevant, other.relevant)
        if row.diagram and other.diagram:  # before_merge makes a figure of it
            values.pop("diagram_caption", None)
            lost = [(name, value) for name, value in lost if name != "Diagram"]
        added = "\n".join(text for text in (other.summary, page_text(other) and page_text(other).html) if text)
        added = f"<h3>{html.escape(other.title)}</h3>\n{added}"
        if page_text(row):  # before_merge puts it there
            values.pop("summary", None)
        else:
            values["summary"] = "\n".join(filter(None, (row.summary, added)))
        values.pop("auto_captions", None)
        return values, [(name, value) for name, value in lost if name not in ("Title", "Write captions from the figure file names")]

    def before_merge(self, row, other):
        for work in other.papers + other.talks:
            work.project = row.slug
        for figure in other.figures:
            figure.caption = other.caption(figure) or None  # captions made from file names
        if row.diagram and other.diagram and row.diagram != other.diagram:
            other.figures.append(Figure(src=other.diagram, caption=other.diagram_caption, position=len(other.figures)))
        hand_over(row, other)
        text = page_text(row)
        if text:
            its = page_text(other)
            text.html += f"\n<h3>{html.escape(other.title)}</h3>\n" + "\n".join(filter(None, (other.summary, its and its.html)))
        redirect_links(f"research/{other.page}", f"research/{row.page}")


def page_text(topic):
    """The text of a project whose page is written by hand."""
    page = Page.get(f"research/{topic.page}")
    return ContentBlock.get(page.content, "body") if page and page.content else None


class Figures(Section):
    key = "figures"
    quick_add = True
    title = "Figures"
    singular = "Figure"
    icon = "bi-images"
    description = "The plots of each research project."
    model = Figure
    pages = ["index.html", "research.html", "teaching/works.html"]
    scope = "topic_id"
    scope_label = "Project"
    columns = ["src", "caption"]
    fields = [
        Field("src", "Figure", "file", required=True, store=media.figure, base="research",
              help="A picture or a PDF. The web version and the thumbnail are made for you."),
        Field("full", "High-resolution version", "file", store=media.figure, base="research",
              help="Filled in by the upload above."),
        Field("caption", "Caption", "textarea"),
    ]

    def urls(self, row):
        return [*self.pages, f"research/{db.session.get(Topic, row.topic_id).page}"]

    def scopes(self):
        return [(t.id, t.title) for t in Topic.ordered()]

    merge_note = PICTURES_NOTE

    def merged(self, row, other):
        return {}, []

    def joined(self, row, other):
        image, caption = join_pictures(f"research/{row.src}", row.topic.caption(row),
                                       f"research/{other.src}", other.topic.caption(other))
        return {**media.merged_plot(image), "caption": caption}


class Notes(Section):
    key = "notes"
    quick_add = True
    title = "Lecture notes"
    singular = "Note"
    icon = "bi-file-earmark-pdf"
    description = "The PDF cards on Notes of Theoretical Physics."
    model = LectureNote
    pages = ["teaching/lecture_canary.html", "teaching/works.html"]
    columns = ["title", "pdf"]
    fields = [
        Field("title", "Title", required=True),
        label_field("that of the publication with the same title, or Notes"),
        Field("pdf", "PDF", "file", required=True, store=media.note,
              help="The cover and page previews are made for you."),
        Field("preview", "Preview name", help="Filled in by the upload: images/pdf-previews/NAME-cover.jpg and pages."),
        Field("authors", "Authors", help="Separated by ;. Leave empty when it is only you."),
        affiliations_field(),
        Field("date", "Date", help="2026-07-14 or 2026"),
        Field("topics", "Topics", help="Separated by ;. For search engines.", joins="; "),
    ]


class News(Section):
    key = "news"
    quick_add = True
    title = "What's New"
    singular = "News item"
    icon = "bi-megaphone"
    description = "Entries on the What's New page, newest first."
    model = NewsItem
    pages = ["whatsnew.html"]
    newest_first = True
    columns = ["title", "date"]
    fields = [
        Field("title", "Headline", required=True),
        Field("date", "Date", help="For example: 28 December 2026"),
        Field("text", "Text", "html"),
    ]

    def merged(self, row, other):
        values, lost = super().merged(row, other)
        title = f"<strong>{html.escape(other.title)}</strong>" if words(other.title) != words(row.title) else ""
        values["text"] = "\n".join(filter(None, (row.text, " ".join(filter(None, (title, other.text))))))
        return values, [(name, value) for name, value in lost if name != "Headline"]


RESEARCH = [Publications(), PaperFigures(), Talks(), TalkFigures(), Research(), Figures(), Notes(), News()]
