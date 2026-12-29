"""A new PDF brings its pictures and texts by itself, from the forms and from the API."""
from extra_utils.arxiv import ArxivError
from extra_utils.media import MediaError
from extra_utils.sync import save
from models import db


def pull(section, row, old_pdf=None):
    """Returns (what was added, what went wrong). The entry is saved already, whatever comes of this."""
    if not getattr(row, "pdf", None) or row.pdf == old_pdf:
        return [], None
    try:
        added = section.pull(row)
    except (ArxivError, MediaError) as error:
        db.session.rollback()
        return [], str(error)
    if added:
        save(*section.urls(row))
    return added, None
