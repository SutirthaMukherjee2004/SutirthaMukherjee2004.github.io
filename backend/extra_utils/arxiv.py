"""Finds the owner's papers on arXiv and turns them into publications.

INSPIRE keeps an author profile that is tied to one person, so its papers are surely the owner's.
arXiv only knows names: papers found by name alone are offered, never taken without asking.
"""
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from config import BROWSER, MEDIA_DIR
from extra_utils import media
from extra_utils.figures import paper_figures, pdf_abstract
from models import Publication, PublicationFigure, Setting, SocialLink
from sections import SECTIONS

ATOM = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
ARXIV_ID = re.compile(r"(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?")
INSPIRE = "https://inspirehep.net"
SYMBOLS = {"\\nu": "ν", "\\alpha": "α", "\\beta": "β", "\\gamma": "γ", "\\Lambda": "Λ", "\\sigma": "σ",
           "\\rho": "ρ", "\\tau": "τ", "\\mu": "μ", "\\sim": "∼", "\\times": "×", "\\odot": "⊙"}


class ArxivError(Exception):
    pass


def fetch(url, tries=3):
    if BROWSER:
        from extra_utils.browser import fetch as get
        try:
            return get(url)
        except OSError as error:  # not every website answers a program in a browser
            raise ArxivError(f"{urllib.parse.urlparse(url).hostname} gives this file only to people, not to a website. Please "
                             "download it and upload it here") from error
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (academic website)"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == tries - 1:
                raise ArxivError(f"{urllib.parse.urlparse(url).hostname} did not answer: {error}") from error
            time.sleep(3 * (attempt + 1))  # arXiv asks for three seconds between calls


def find_papers():
    """Every arXiv paper that may be the owner's, newest first, with what is known about it."""
    records = inspire_records()
    sure = {r["arxiv"]: r for r in records if r["arxiv"]}
    name = Setting.get("title")
    if BROWSER:
        papers = {p["id"]: p for p in inspire_query(" or ".join(f"arxiv:{number}" for number in sure))} if sure else {}
        return marked(papers, sure)
    papers = {p["id"]: p for p in query(search_query=f'au:"{name}"', max_results=100, sortBy="submittedDate")}
    missing = [i for i in sure if i not in papers]
    if missing:
        papers.update({p["id"]: p for p in query(id_list=",".join(missing), max_results=len(missing))})
    return marked(papers, sure)


def marked(papers, sure):
    for paper in papers.values():
        paper["sure"] = paper["id"] in sure
        paper["added"] = existing(paper) is not None
    return sorted(papers.values(), key=lambda p: p["date"], reverse=True)


def inspire_query(text):
    """The same as query(), from INSPIRE: arXiv's own search does not answer a program in a browser."""
    fields = "titles,abstracts,authors.full_name,arxiv_eprints,preprint_date,earliest_date,dois,publication_info"
    found = json.loads(fetch(f"{INSPIRE}/api/literature?size=250&fields={fields}&q={urllib.parse.quote(text)}"))
    papers = []
    for record in (hit["metadata"] for hit in found["hits"]["hits"]):
        for eprint in record.get("arxiv_eprints", [])[:1]:
            where = next((p for p in record.get("publication_info", []) if p.get("journal_title")), {})
            papers.append({
                "id": eprint["value"],
                "title": plain(record["titles"][0]["title"]),
                "authors": [" ".join(reversed(a["full_name"].split(", ", 1))) for a in record.get("authors", [])],
                "date": record.get("preprint_date") or record.get("earliest_date", ""),
                "abstract": tidy(next((a["value"] for a in record.get("abstracts", [])), "")),
                "journal": " ".join(filter(None, (where.get(k) for k in ("journal_title", "journal_volume", "artid")))),
                "doi": next((d["value"] for d in record.get("dois", [])), ""),
                "field": (eprint.get("categories") or [""])[0],
            })
    return papers


def query(**parameters):
    if BROWSER:
        return inspire_query(" or ".join(f"arxiv:{number}" for number in parameters["id_list"].split(",")))
    root = ET.fromstring(fetch("https://export.arxiv.org/api/query?" + urllib.parse.urlencode(parameters)))
    papers = []
    for entry in root.findall("a:entry", ATOM):
        match = ARXIV_ID.search(entry.findtext("a:id", "", ATOM))
        if match:
            papers.append({
                "id": match.group(1),
                "title": plain(entry.findtext("a:title", "", ATOM)),
                "authors": [a.text for a in entry.findall("a:author/a:name", ATOM)],
                "date": entry.findtext("a:published", "", ATOM)[:10],
                "abstract": tidy(entry.findtext("a:summary", "", ATOM)),
                "journal": plain(entry.findtext("x:journal_ref", "", ATOM)),
                "doi": entry.findtext("x:doi", "", ATOM),
                "field": entry.find("x:primary_category", ATOM).get("term"),
            })
    return papers


def inspire_records():
    """The papers of the INSPIRE profile linked on the home page."""
    links = " ".join(link.href for link in SocialLink.query)
    author = re.search(r"inspirehep\.net/authors/(\d+)", links)
    if not author:
        return []
    fields = "arxiv_eprints,citation_count,control_number,abstracts,documents,authors.full_name,authors.raw_affiliations"
    data = json.loads(fetch(f"{INSPIRE}/api/literature?size=250&q=authors.recid:{author.group(1)}&fields={fields}"))
    return [{"record": str(h["metadata"]["control_number"]), "citations": h["metadata"].get("citation_count", 0),
             "arxiv": next((e["value"] for e in h["metadata"].get("arxiv_eprints", [])), None),
             "abstract": tidy(next((a["value"] for a in h["metadata"].get("abstracts", [])), "")),
             "affiliations": affiliation_lines(h["metadata"].get("authors", [])),
             "pdf": next((d["url"] for d in h["metadata"].get("documents", [])), None)}
            for h in data["hits"]["hits"]]


def affiliation_lines(authors):
    """S. Mukherjee, S. Majumdar | TIFR, Mumbai - one line for each institute, in the order of the authors."""
    institutes = {}
    for author in authors:
        name = short_name(" ".join(reversed(author["full_name"].split(", ", 1))))
        for place in author.get("raw_affiliations", []):
            institute = re.sub(r"\s+", " ", place["value"]).strip(" ,;")
            if re.match(r"[^\W_]", institute) and len(institute) > 5:  # leaves out broken pieces of an address
                names = institutes.setdefault(institute, [])
                names.extend([name] if name not in names else [])
    return "\n".join(f"{', '.join(names)} | {institute}" for institute, names in institutes.items())


def plain(text):
    """Titles come with a little TeX in them."""
    text = re.sub(r"\\(?:textit|emph|mathrm|text|textbf|textsc|rm)\s*\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"\1/\2", text)
    for code, sign in SYMBOLS.items():
        text = text.replace(code, sign)
    return re.sub(r"\s+", " ", re.sub(r"[${}]", "", text)).strip()


def tidy(text):
    """An abstract as plain paragraphs. Formulas stay between their dollar signs, for KaTeX to draw."""
    parts = re.split(r"(\$[^$]*\$)", re.sub(r"(\w)-\n(\w)", r"\1\2", text.strip()))
    parts[1::2] = [html.unescape(formula) for formula in parts[1::2]]
    for i in range(0, len(parts), 2):
        part = re.sub(r"</?(?:p|br|div)\b[^>]*>", "\n\n", parts[i])
        part = html.unescape(re.sub(r"</?[a-z][^>]*>", "", part))
        part = re.sub(r"\\textsc\s*\{([^{}]*)\}", lambda m: m.group(1).upper(), part)
        part = re.sub(r"\\(?:textit|emph|text|textbf|textrm|rm|it)\s*\{([^{}]*)\}", r"\1", part)
        part = re.sub(r"\\([%&#_])", r"\1", part).replace("\\,", " ").replace("\\ ", " ")
        part = re.sub(r"(?:(?<=\S)|^)~", " ", part)  # a tie between words; " ~4" means about
        parts[i] = re.sub(r"(?<=\w)[ \t]+(?=[.,;](?:\s|$))", "", part)
    paragraphs = re.split(r"\n\s*\n", "".join(parts))
    return "\n\n".join(re.sub(r"\s+", " ", p).strip() for p in paragraphs if p.strip())


def squash(text):
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"<[^>]+>|&[a-z]+;", "", text.lower()))


def existing(paper):
    """The publication that already is this paper, by number or by title."""
    title = squash(paper["title"])
    for row in Publication.query:
        if row.arxiv == paper["id"] or title in (squash(row.title), squash(row.listing_title or "")):
            return row
    return None


def short_name(author):
    first, *rest = author.split()
    return " ".join(["-".join(part[0] + "." for part in first.split("-") if part), *rest]) if rest else author


def author_line(authors):
    """S. Mukherjee, A. Caldwell - with the owner's own name highlighted."""
    owner = Setting.get("title").split()
    names = []
    for author in authors:
        first, *rest = author.split()
        short = html.escape(short_name(author))
        mine = rest and first[0] == owner[0][0] and rest[-1] == owner[-1]
        names.append(f'<span class="me">{short}</span>' if mine else short)
    return ", ".join(names)


def add_paper(number):
    """Add one paper with its coauthors, links, citations and the figures of its PDF."""
    found = query(id_list=number)
    if not found:
        raise ArxivError(f"INSPIRE does not know {number} yet. Please add the paper with its PDF, or try again in some days"
                         if BROWSER else f"arXiv has no paper {number}")
    paper = found[0]
    record = next((r for r in inspire_records() if r["arxiv"] == paper["id"]), None)
    row = existing(paper)
    # Everything slow happens before the first write, so the database is never kept waiting.
    figures = [] if row and row.figures else make_figures(fetch(f"https://arxiv.org/pdf/{paper['id']}"),
                                                          paper["id"].replace("/", "-"))
    values = {
        "title": html.escape(paper["title"], quote=False),
        "authors": author_line(paper["authors"]),
        "year": paper["date"][:4],
        "venue": paper["journal"] or f"arXiv:{paper['id']} [{paper['field']}]",
        "pdf": f"https://arxiv.org/pdf/{paper['id']}",
        "doi": f"https://doi.org/{paper['doi']}" if paper["doi"] else None,
        "cite": f"https://arxiv.org/bibtex/{paper['id']}",
        "citations": 0,
        "arxiv": paper["id"],
        "abstract": paper["abstract"],
        **(inspire_values(record) if record else {}),
    }
    if row is None:
        row = SECTIONS["publications"].create(values)
    else:  # keep what was written by hand, fill in what is missing
        row.update({k: v for k, v in values.items() if v and not getattr(row, k)})
    if figures:
        row.figures = figures
    return row


def inspire_values(record):
    return {"ads": f"{INSPIRE}/literature/{record['record']}", "citations": record["citations"],
            "affiliations": record["affiliations"] or None,
            "cite": f"{INSPIRE}/api/literature/{record['record']}?format=bibtex"}


def make_figures(pdf, paper, loose=False):
    """Store each figure of a PDF as pictures for the website."""
    figures = []
    try:
        for label, caption, image in paper_figures(pdf, loose):
            name = f"fig-{label.lower().replace('.', '-')}" if label else f"picture-{len(figures) + 1}"
            figures.append(PublicationFigure(src=media.paper_figure(image, paper, name), label=label, caption=caption,
                                             position=len(figures)))
    except RuntimeError as error:
        raise ArxivError(f"The PDF of {paper} cannot be read: {error}") from error
    return figures


def read_pdf(row, record):
    """The paper itself: a file of the website, a link, or the copy INSPIRE keeps."""
    address = row.pdf or (record or {}).get("pdf")
    if not address:
        return None
    if "://" in address:
        return fetch(address)
    path = MEDIA_DIR / urllib.parse.unquote(address)
    return path.read_bytes() if path.is_file() else None


def complete(row, records=None):
    """Fill in the abstract, the affiliations and the figures of any listed paper, on arXiv or not. Returns what was added."""
    if row.abstract and row.figures and row.affiliations:
        return []
    if records is None:
        try:
            records = inspire_records()
        except ArxivError:  # the PDF alone has most of it
            records = []
    record = record_of(row, records)
    abstract = row.abstract
    if not abstract and row.arxiv:
        abstract = next((p["abstract"] for p in query(id_list=row.arxiv)), "")
    abstract = abstract or (record or {}).get("abstract")
    pdf = read_pdf(row, record) if not (abstract and row.figures) else None
    if not abstract and pdf:
        abstract = pdf_abstract(pdf)
    figures = make_figures(pdf, row.arxiv.replace("/", "-") if row.arxiv else row.slug, loose=not row.arxiv) \
        if pdf and not row.figures else []
    added = []
    if abstract and not row.abstract:
        row.abstract = abstract
        added.append("abstract")
    if record and record["affiliations"] and not row.affiliations:
        row.affiliations = record["affiliations"]
        added.append("affiliations")
    if figures:
        row.figures = figures
        added.append(f"{len(figures)} figures")
    return added


def record_of(row, records):
    """The INSPIRE entry of a listed paper."""
    linked = re.search(r"inspirehep\.net/literature/(\d+)", row.ads or "")
    if linked:
        return next((r for r in records if r["record"] == linked.group(1)), None)
    return next((r for r in records if row.arxiv and r["arxiv"] == row.arxiv), None)


def refresh():
    """Update the citation counts from INSPIRE, and link the papers it has listed since they were added."""
    records = inspire_records()
    changed = 0
    for row in Publication.query:
        record, linked = record_of(row, records), "inspirehep.net/literature/" in (row.ads or "")
        if record and (not linked or record["citations"] != row.citations):
            values = {"citations": record["citations"]} if linked else inspire_values(record)
            row.update({k: v for k, v in values.items() if k != "affiliations" or not row.affiliations})
            changed += 1
    return changed
