"""Cuts the figures out of a paper's PDF, each with its caption."""
import re
import unicodedata

from PIL import Image

try:
    import pymupdf
except ImportError:  # in a browser
    from extra_utils import pdfium as pymupdf

CAPTION = re.compile(r"^\s*(?:Fig\.?|Figure)\s*((?:[A-Z]\.?)?\d+(?:\.\d+)*)\s*[.:]\s*", re.I)
GAP = 14     # points between two parts of one figure
MARGIN = 5
ZOOM = 2.6


def paper_figures(pdf, loose=False):
    """Yield (number, caption, image) for every figure in the PDF.

    With `loose`, pictures without a "Figure 1:" follow, with None as number: slides and theses have them.
    """
    seen, used = set(), {}
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        for page in document:
            blocks = [(pymupdf.Rect(b[:4]), b[4]) for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
            captions = [(rect, text) for rect, text in blocks if CAPTION.match(text)]
            graphics = _graphics(page, blocks) if captions else []
            for rect, text in sorted(captions, key=lambda c: (round(c[0].y0 / 25), c[0].x0)):
                number = CAPTION.match(text).group(1)
                area = _figure_area(page, rect, blocks, captions, graphics)
                if number in seen or area is None:
                    continue
                seen.add(number)
                used.setdefault(page.number, []).append(area)
                yield number, _caption_text(rect, text, blocks), _picture(page, area)
        if loose:
            for page, area in _loose_pictures(document, used):
                yield None, "", _picture(page, area)


def _picture(page, area):
    pixels = page.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM), clip=area, alpha=False)
    return Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)


def _loose_pictures(document, used):
    """Larger pasted pictures that belong to no caption. Each one once: slides repeat their logo."""
    seen = set()
    for page in list(document)[1:]:  # the first page is a cover
        words = page.get_text("words")
        found = []
        for info in sorted(page.get_image_info(hashes=True), key=lambda i: -pymupdf.Rect(i["bbox"]).get_area()):
            area = pymupdf.Rect(info["bbox"]) & page.rect
            taken = used.get(page.number, []) + found
            if (info["digest"] in seen or area.width < 110 or area.height < 80 or area.width > 6 * area.height
                    or area.get_area() < .06 * page.rect.get_area()
                    or any((area & other).get_area() > .3 * area.get_area() for other in taken)
                    or sum(pymupdf.Rect(w[:4]).intersects(area) for w in words) > 60):
                continue
            seen.add(info["digest"])
            found.append(area)
        for area in sorted(found, key=lambda a: (round(a.y0 / 25), a.x0)):
            yield page, area


def _graphics(page, blocks):
    """Rectangles of everything drawn or pasted on the page, without rules, page-wide backgrounds and text boxes."""
    rects = [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
    rects += page.cluster_drawings(x_tolerance=GAP, y_tolerance=GAP)
    size = page.rect
    return [r & size for r in rects
            if r.width > 8 and r.height > 8 and not (r.width > .95 * size.width and r.height > .95 * size.height)
            and not any(len(text) > 300 and (b & r).get_area() > .4 * r.get_area() for b, text in blocks)]


def _figure_area(page, caption, blocks, captions, graphics):
    """The drawings that belong to a caption: above it, in its column, below the text before them."""
    middle = page.rect.width / 2
    wide = caption.x0 < middle - 30 and caption.x1 > middle + 30
    left, right = (0, page.rect.width) if wide else (0, middle + 8) if caption.x1 < middle + 30 else (middle - 8, page.rect.width)

    def in_column(rect):
        return rect.x0 < right and rect.x1 > left and (wide or left <= (rect.x0 + rect.x1) / 2 <= right)

    above = [r for r in graphics if in_column(r) and r.y0 < caption.y0 and r.y1 <= caption.y0 + 6]
    earlier = [r.y1 for r, _ in captions if r.y1 <= caption.y0 and in_column(r)]
    # Running text also ends a figure; labels inside a plot are short and lie on the drawing.
    earlier += [r.y1 for r, text in blocks if r.y1 <= caption.y0 and in_column(r) and len(text) > 160
                and r.width > .3 * page.rect.width and not any((r & g).get_area() > .5 * r.get_area() for g in above)]
    # Only text that has the figure below it counts as "before".
    if above:
        bottom = max(r.y1 for r in above)
        top = max([y for y in earlier if y < bottom - 12], default=0)
        above = [r for r in above if r.y1 > top + 4]
    if not above:
        return None
    area = pymupdf.Rect(above[0])
    for rect in above[1:]:
        area |= rect
    drawn = pymupdf.Rect(area)
    for rect, text in blocks:  # axis labels and panel titles next to the drawing, not the other column
        beside = drawn.x0 - GAP <= rect.x0 and rect.x1 <= drawn.x1 + GAP
        if beside and len(text) < 100 and rect.intersects(drawn + (-GAP, -GAP, GAP, GAP)) \
                and top - 1 <= rect.y0 and rect.y1 <= caption.y0 + 1:
            area |= rect
    area = (area + (-MARGIN, -MARGIN, MARGIN, MARGIN)) & page.rect
    area.y1 = min(area.y1, caption.y0 - 1)
    return area if area.width > 60 and area.height > 40 else None


def _caption_text(rect, text, blocks):
    """The whole caption. A formula in it splits it into several blocks."""
    end = pymupdf.Rect(rect)
    start = next(i for i, (r, t) in enumerate(blocks) if r == rect and t == text)
    for part, more in blocks[start + 1:]:
        if CAPTION.match(more) or part.x0 < rect.x0 - 3 or not end.y0 - 3 <= part.y0 <= end.y1 + 2:
            break
        end |= part
        text += " " + more
    return _clean(CAPTION.sub("", text, count=1))


def _clean(text):
    text = re.sub("[\ufb00-\ufb04]", lambda m: unicodedata.normalize("NFKC", m.group()), text)  # one-letter "fi"
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    return re.sub(r"\s+", " ", text).strip()


def pdf_abstract(pdf):
    """The paragraph under "Abstract" on the first pages. Formulas do not survive this."""
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        for page in list(document)[:4]:
            found = re.search(r"^\s*abstract\b[.:\s-]*(.+?)(?=^\s*(?:keywords|contents|(?:\d|I)\.?\s+introduction)\b|\Z)",
                              page.get_text(), re.I | re.M | re.S)
            if found:
                return _clean(found.group(1))
    return ""


def slides(pdf, most=150):
    """Yield (number, image) for every page."""
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        for page in list(document)[:most]:
            zoom = 1600 / page.rect.width
            pixels = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            yield page.number + 1, Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)


def first_page(pdf):
    """(title, text) of the first page. The title is what is written largest."""
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        page = document[0]
        if hasattr(page, "sizes"):
            lines = page.sizes()
        else:
            lines = [(max(span["size"] for span in line["spans"]), "".join(span["text"] for span in line["spans"]))
                     for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])]
        lines = [(size, words.strip()) for size, words in lines if len(re.findall(r"[^\W\d_]", words)) > 2]
        largest = max((size for size, _ in lines), default=0)
        return _clean("\n".join(words for size, words in lines if size > .93 * largest))[:300], page.get_text()
