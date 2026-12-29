"""The part of PyMuPDF that this website uses, on top of PDFium.

PyMuPDF does not run in a browser, PDFium does. With this module extra_utils/figures.py and extra_utils/media.py read
PDFs on github.io just as they do on a computer: `import extra_utils.pdfium as pymupdf`.
"""
import ctypes
import hashlib
from collections import namedtuple

CELL = 2  # points; drawings are gathered on a grid this fine

Matrix = namedtuple("Matrix", "x y")
Pixmap = namedtuple("Pixmap", "width height samples")


class Rect:
    """x0, y0, x1, y1 in points, counted from the top left."""

    def __init__(self, *box):
        box = box[0] if len(box) == 1 else box
        self.x0, self.y0, self.x1, self.y1 = box

    def __iter__(self):
        return iter((self.x0, self.y0, self.x1, self.y1))

    def __eq__(self, other):
        return tuple(self) == tuple(other)

    def __and__(self, other):
        box = max(self.x0, other.x0), max(self.y0, other.y0), min(self.x1, other.x1), min(self.y1, other.y1)
        return Rect(box) if box[0] <= box[2] and box[1] <= box[3] else Rect(0, 0, 0, 0)

    def __or__(self, other):
        return Rect(min(self.x0, other.x0), min(self.y0, other.y0), max(self.x1, other.x1), max(self.y1, other.y1))

    def __add__(self, more):
        return Rect(*(a + b for a, b in zip(self, more)))

    def intersects(self, other):
        return self.x0 < other.x1 and other.x0 < self.x1 and self.y0 < other.y1 and other.y0 < self.y1

    def get_area(self):
        return max(0, self.width) * max(0, self.height)

    width = property(lambda self: self.x1 - self.x0)
    height = property(lambda self: self.y1 - self.y0)


def _frame(item):
    """The smallest of the frames that cut an object off, as left, bottom, right, top."""
    clip, frame = raw.FPDFPageObj_GetClipPath(item), None
    x, y = ctypes.c_float(), ctypes.c_float()
    for path in range(max(0, raw.FPDFClipPath_CountPaths(clip)) if clip else 0):
        points = []
        for number in range(max(0, raw.FPDFClipPath_CountPathSegments(clip, path))):
            if raw.FPDFPathSegment_GetPoint(raw.FPDFClipPath_GetPathSegment(clip, path, number), x, y):
                points.append((x.value, y.value))
        if points:
            across, up = zip(*points)
            box = min(across), min(up), max(across), max(up)
            frame = tuple(f(a, b) for f, a, b in zip((max, max, min, min), frame, box)) if frame else box
    return frame if frame and frame[0] <= frame[2] and frame[1] <= frame[3] else None


class Page:
    def __init__(self, page, number):
        self.page, self.number = page, number
        self.left, bottom, right, self.top = page.get_bbox()
        self.rect = Rect(0, 0, right - self.left, self.top - bottom)
        self._text = self._found = None

    def _rect(self, left, bottom, right, top):
        return Rect(left - self.left, self.top - top, right - self.left, self.top - bottom)

    def _lines(self):
        """Every line as [Rect, text, [(Rect, text) of its parts], size of its letters], in the order of the PDF."""
        if self._text is None:
            text, self._text = self.page.get_textpage(), []
            for i in range(text.count_rects()):
                box = text.get_rect(i)
                words = text.get_text_bounded(*box).strip()
                if not words:
                    continue
                area = self._rect(*box)
                line = self._text[-1] if self._text else None
                shared = min(area.y1, line[0].y1) - max(area.y0, line[0].y0) if line else 0
                if line and shared > .4 * min(area.height, line[0].height) and -2 <= area.x0 - line[0].x1 < 2 * area.height:
                    line[1] += (" " if area.x0 - line[0].x1 > .22 * area.height else "") + words
                    line[0] |= area
                    line[2].append((area, words))
                else:
                    at = text.get_index((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 9, 9)
                    letter = raw.FS_RECTF()
                    raw.FPDFText_GetLooseCharBox(text, at or 0, letter)
                    self._text.append([area, words, [(area, words)], abs(letter.top - letter.bottom)])
        return self._text

    def _blocks(self):
        """Lines that stand below each other, close enough to be one paragraph."""
        blocks = []
        for area, words, _, _ in self._lines():
            last = blocks[-1] if blocks else None
            if last and -3 < area.y0 - last[1].y1 < .75 * min(area.height, last[1].height) + 2 \
                    and area.x0 < last[0].x1 and area.x1 > last[0].x0 \
                    and .6 < area.height / max(1, last[1].height) < 1.7:
                blocks[-1] = [last[0] | area, area, f"{last[2]}\n{words}"]
            else:
                blocks.append([area, area, words])
        return [(*area, text + "\n", number, 0) for number, (area, _, text) in enumerate(blocks)]

    def get_text(self, kind="text"):
        if kind == "blocks":
            return self._blocks()
        if kind == "words":
            return [(*area, word) for line in self._lines() for area, words in line[2] for word in words.split()]
        return "\n".join(block[4] for block in self._blocks())

    def sizes(self):
        """(size of the letters, line) pairs."""
        return [(size, words) for _, words, _, size in self._lines()]

    def _objects(self):
        """(object, Rect) of the pictures and drawings. A drawing that was put in as a whole counts as one."""
        if self._found is None:
            self._found = [found for found in self._visible(None, lambda box: self._rect(*box)) if found[1].get_area() or found[1].width]
        return self._found

    def _visible(self, form, place, depth=0):
        """(object, Rect) of everything in a drawing, or on the page. What runs out of its frame is cut off there."""
        kinds = [raw.FPDF_PAGEOBJ_IMAGE, raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_SHADING, raw.FPDF_PAGEOBJ_FORM]
        if form:
            kinds.append(raw.FPDF_PAGEOBJ_TEXT)
        for item in self.page.get_objects(filter=kinds, max_depth=1, form=form):
            try:
                area, frame = place(item.get_bounds()) & self.rect, _frame(item)
            except pdfium.PdfiumError:
                continue
            if frame:
                area &= place(frame)
            if item.type == raw.FPDF_PAGEOBJ_FORM and depth < 5:
                matrix = item.get_matrix()
                inside = list(self._visible(item, lambda box, matrix=matrix: place(matrix.on_rect(*box)), depth + 1))
                around = None
                for _, part in inside:
                    if part.width or part.height:
                        around = around | part if around else part
                if not around:
                    continue
                if around.get_area() > .8 * self.rect.get_area():  # the page itself
                    yield from inside
                    continue
                area = around
            yield item, area

    def get_image_info(self, hashes=False):
        found = []
        for item, area in self._objects():
            if item.type == raw.FPDF_PAGEOBJ_IMAGE:
                digest = hashlib.md5(bytes(item.get_data())).digest() if hashes else None
                found.append({"bbox": tuple(area), "digest": digest})
            elif item.type == raw.FPDF_PAGEOBJ_FORM and hashes:
                found.append({"bbox": tuple(area), "digest": (self.number, *map(round, area))})
        return found

    def cluster_drawings(self, x_tolerance=3, y_tolerance=3):
        """The areas covered by drawings; those closer than the tolerance are one."""
        across, down = int(self.rect.width // CELL) + 1, int(self.rect.height // CELL) + 1
        boxes = {(int(a.x0 // CELL), int(a.y0 // CELL), int(a.x1 // CELL), int(a.y1 // CELL)): a
                 for item, a in self._objects() if item.type != raw.FPDF_PAGEOBJ_IMAGE
                 and item.type != raw.FPDF_PAGEOBJ_TEXT and not (a.width > .95 * self.rect.width and a.height > .95 * self.rect.height) and (a.width or a.height)}
        grid = [bytearray(across) for _ in range(down)]
        reach_x, reach_y = int(x_tolerance / 2 // CELL), int(y_tolerance / 2 // CELL)
        for x0, y0, x1, y1 in boxes:
            x0, x1 = max(0, x0 - reach_x), min(across, x1 + reach_x + 1)
            for y in range(max(0, y0 - reach_y), min(down, y1 + reach_y + 1)):
                grid[y][x0:x1] = b"\1" * (x1 - x0)
        place, number = {}, 0
        for y in range(down):
            for x in range(across):
                if grid[y][x]:
                    number += 1
                    grid[y][x], rest = 0, [(x, y)]
                    while rest:
                        cx, cy = rest.pop()
                        place[cx, cy] = number
                        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                            if 0 <= nx < across and 0 <= ny < down and grid[ny][nx]:
                                grid[ny][nx] = 0
                                rest.append((nx, ny))
        areas = {}
        for (x0, y0, _, _), area in boxes.items():
            key = place[min(across - 1, max(0, x0)), min(down - 1, max(0, y0))]
            areas[key] = areas[key] | area if key in areas else area
        return list(areas.values())

    def get_pixmap(self, matrix, clip=None, alpha=False):
        area = (clip & self.rect) if clip else self.rect
        crop = (area.x0, self.rect.y1 - area.y1, self.rect.x1 - area.x1, area.y0)
        image = self.page.render(scale=matrix.x, crop=crop).to_pil().convert("RGB")
        return Pixmap(image.width, image.height, image.tobytes())


class open:  # noqa: A001, N801 - called like PyMuPDF's
    def __init__(self, path=None, stream=None, filetype=None):
        global pdfium, raw  # loaded when the first PDF comes: a browser gets the library a little later than the rest
        import pypdfium2 as pdfium
        import pypdfium2.raw as raw
        try:
            self.document = pdfium.PdfDocument(stream if stream is not None else str(path))
        except pdfium.PdfiumError as error:
            raise RuntimeError(str(error)) from error

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.document.close()

    def __len__(self):
        return len(self.document)

    def __getitem__(self, number):
        if number >= len(self):
            raise IndexError(number)
        return Page(self.document[number], number)
