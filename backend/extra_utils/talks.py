"""Takes a talk apart: every slide as a picture, the plots on the slides, the title and the date."""
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

from config import MEDIA_DIR
from extra_utils import media
from extra_utils.figures import first_page, paper_figures, slides
from models import TalkFigure

DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s,]+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?[\s,]+(20\d\d)\b", re.I)
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def title_from_name(address):
    """Until the PDF is read: "my-talk_2026.pdf" is "My talk 2026"."""
    name = re.sub(r"[\s_-]+", " ", Path(unquote(urlparse(address).path)).stem).strip()
    return name[:1].upper() + name[1:] or "Talk"


def read_talk(row):
    """Fill in what the talk does not have yet. Returns what was added."""
    if not row.pdf or row.figures:
        return []
    if "://" in row.pdf:
        from extra_utils.arxiv import fetch
        pdf = fetch(row.pdf)
    else:
        pdf = (MEDIA_DIR / unquote(row.pdf)).read_bytes()
    try:
        title, text = first_page(pdf)
        pictures = [(f"slide-{number}", str(number), image) for number, image in slides(pdf)]
        pictures += [(f"plot-{number}", None, image) for number, (_, _, image) in enumerate(paper_figures(pdf, loose=True), 1)]
    except (RuntimeError, ValueError) as error:
        raise media.MediaError(f"the PDF cannot be read: {error}") from error
    row.figures = [TalkFigure(src=media.paper_figure(image, row.slug, name, "talks"), label=label, position=position)
                   for position, (name, label, image) in enumerate(pictures)]
    count = sum(1 for _, label, _ in pictures if label)
    added = [f"{count} slides", f"{len(pictures) - count} plots"]
    if title and row.title == title_from_name(row.pdf):
        row.title = title
        added.append("title")
    date = DATE.search(text)
    if date and not row.date:
        month = next(name for name in MONTHS if name.lower().startswith(date.group(2).lower()))
        row.date = f"{int(date.group(1))} {month} {date.group(3)}"
        added.append("date")
    return added
