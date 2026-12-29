from extra_utils import media
from extra_utils.icons import BRANDS
from models import Education, Experience, FeatureCard, Interest, SocialLink, Translation

from .base import Field, Section

GRAPH_HIGHLIGHTS = [
    ("tifr-all", "All TIFR semesters"),
    ("tifr-pre-summer", "Summer before TIFR"),
    ("tifr-summer", "TIFR summer"),
    ("iitm-bs", "All of IIT Madras"),
    ("sem8", "IISER semester 8"),
    ("mpp-summer", "IISER summer 3 and winter 4"),
    ("iisc-summer", "IISER summer 2"),
    ("astronomy-institutes", "IISER winter 1"),
    ("sem2", "IISER semester 2 and summer 1"),
]


class Experiences(Section):
    key = "experience"
    quick_add = True
    title = "Experience"
    singular = "Experience"
    icon = "bi-briefcase"
    description = "The timeline on the home page, newest first."
    model = Experience
    newest_first = True
    columns = ["title", "organisation", "duration"]
    fields = [
        Field("title", "Position", required=True, joins=" / "),
        Field("organisation", "Institute", required=True, joins=" / "),
        Field("duration", "Dates", joins="; "),
        Field("description", "Description", "html"),
        Field("logo", "Logo", "file", required=True, store=media.plain_image),
        Field("logo_alt", "Logo description"),
        Field("logo_size", "Logo size", help="Leave empty for the normal size, or 100% to fill the box."),
        Field("href", "Link", help="Where a click on the card goes, for example research/research_axion.html"),
        Field("highlight", "Highlight in the journey graph", "select", choices=[("", "Nothing")] + GRAPH_HIGHLIGHTS),
        Field("translation", "Translation key", help="The key of its Hindi and Bengali text under Translations.",
              options=lambda: sorted({t.key for t in Translation.query.filter_by(kind="html")})),
    ]


class Educations(Section):
    key = "education"
    quick_add = True
    title = "Education"
    singular = "Degree"
    icon = "bi-mortarboard"
    model = Education
    newest_first = True
    columns = ["degree", "institute"]
    fields = [Field("degree", "Degree", required=True, joins=", "), Field("institute", "Institute", required=True, joins=", ")]


class Interests(Section):
    key = "interests"
    title = "Interests"
    singular = "Interest"
    icon = "bi-lightbulb"
    model = Interest
    columns = ["text"]
    fields = [Field("text", "Interest", required=True, joins=", ")]


class SocialLinks(Section):
    key = "social-links"
    title = "Profile links"
    singular = "Link"
    icon = "bi-link-45deg"
    description = "The icons under your photo."
    model = SocialLink
    columns = ["title", "href"]
    fields = [
        Field("title", "Name", required=True),
        Field("href", "Address", required=True),
        Field("icon", "Icon", required=True, options=lambda: BRANDS,
              help="The logo of a service: " + ", ".join(BRANDS) + ". Or a name from icons.getbootstrap.com, for example bi-globe."),
        Field("external", "Open in a new tab", "checkbox"),
    ]


class Features(Section):
    key = "features"
    title = "Doodle tiles"
    singular = "Tile"
    icon = "bi-grid-3x3-gap"
    description = "The grid of doodles on the home page."
    model = FeatureCard
    columns = ["title", "href", "image"]
    fields = [
        Field("title", "Title", required=True),
        Field("href", "Page", required=True),
        Field("image", "Doodle", "file", required=True, store=media.plain_image),
    ]


HOME = [Experiences(), Educations(), Interests(), SocialLinks(), Features()]
