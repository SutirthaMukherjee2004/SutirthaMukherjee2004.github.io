"""Turns an uploaded file into everything the website needs from it."""
import io
import json
import posixpath
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.utils import secure_filename

from config import BROWSER, INSTANCE_DIR, MAX_FILE_BYTES, MEDIA_DIR, PRIVATE_DIR
from extra_utils import movies

IMAGES = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif"}
PDFS = {".pdf"}
DRAWINGS = {".svg"}
ORIGINALS = ("research/paper-figures-full/", "images/gallery/full/", "talks/originals/")  # only for the owner, also on a public website


class MediaError(Exception):
    pass


def store(upload, folder, allowed):
    """Check an upload and save it below media/<folder> under a free name."""
    name = secure_filename(re.sub(r"\s+", "-", upload.filename))
    stem, suffix = Path(name).stem, Path(name).suffix.lower()
    if not stem or suffix not in allowed:
        raise MediaError(f"use one of {', '.join(sorted(allowed))}")

    target = MEDIA_DIR / folder
    target.mkdir(parents=True, exist_ok=True)
    path = free_path(target / f"{stem}{suffix}")
    upload.save(path)
    try:
        check(path)
    except MediaError:
        path.unlink()
        raise
    return path


def free_path(path):
    """The path itself, or name-2, name-3, ... when it is taken."""
    stem, number = path.stem, 2
    while path.exists():
        path = path.with_name(f"{stem}-{number}{path.suffix}")
        number += 1
    return path


def check(path):
    """A file must be what its name says, and small enough for GitHub (movies are compressed later)."""
    if path.suffix not in movies.VIDEOS and path.stat().st_size > MAX_FILE_BYTES:
        raise MediaError(f"GitHub does not accept files above {MAX_FILE_BYTES // 1024 ** 2} MB")
    if path.suffix in IMAGES | PDFS:
        open_image(path).close()
    if path.suffix in DRAWINGS:
        check_drawing(path)


def check_drawing(path):
    """An SVG can hold programs and load things from other websites. Only a plain drawing is taken."""
    text = path.read_text("utf-8", errors="replace")
    if not drawing_shape(path):
        raise MediaError("the file is damaged or is not what its name says")
    links = re.findall(r"""(?:href|src)\s*=\s*["']\s*([^"']*)|url\(\s*["']?([^"')]*)""", text, re.I)
    if (re.search(r"<\s*(?:[\w-]+:)?(script|foreignObject|iframe|embed|object|handler|set|animate)|\son\w+\s*=|<!ENTITY|@import|&#",
                  text, re.I)
            or any(not re.match(r"#|data:image/(png|jpe?g|webp);", a or b) for a, b in links)):
        raise MediaError("this drawing holds more than a drawing (a program or something from another website)")


def drawing_shape(path):
    """(width over height, width) of an SVG."""
    head = re.search(r"<svg\b[^>]*>", path.read_text("utf-8", errors="replace"))
    box = head and re.search(r"""viewBox\s*=\s*["']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)""", head[0])
    if not box or not float(box[2]):
        return None
    return round(min(3.2, max(0.5, float(box[1]) / float(box[2]))), 3), round(float(box[1]))


def open_image(path):
    """Open a picture, or the first page of a PDF figure."""
    try:
        if path.suffix in PDFS:
            return page_image(path, 0, 1600)
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            return image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
    except (UnidentifiedImageError, OSError, RuntimeError, ValueError, Image.DecompressionBombError) as error:
        raise MediaError("the file is damaged or is not what its name says") from error


def pdf_reader():
    """Loaded when it is needed: it is large. A browser has another one."""
    try:
        import pymupdf
    except ImportError:
        from extra_utils import pdfium as pymupdf
    return pymupdf


def page_image(pdf, number, height):
    pymupdf = pdf_reader()
    with pymupdf.open(pdf) as document:
        page = document[number]
        pixels = page.get_pixmap(matrix=pymupdf.Matrix(*[height / page.rect.height] * 2), alpha=False)
        return Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)


def webp(image, target, size):
    copy = image.copy()
    copy.thumbnail(size if isinstance(size, tuple) else (size, size))
    target.parent.mkdir(parents=True, exist_ok=True)
    copy.save(target, "WEBP", quality=88, method=3 if BROWSER else 6)  # a browser is much slower


@lru_cache
def known_shapes():
    return json.loads((INSTANCE_DIR / "ratios.json").read_text())


@lru_cache(maxsize=None)
def image_shape(name):
    """(width over height, width) of a picture in media/."""
    path = MEDIA_DIR / name
    if BROWSER and path.exists() and not path.stat().st_size:  # the picture itself is not here, see extra_utils/browser.py
        return known_shapes().get(name, (1.4, 0))
    try:
        if path.suffix in DRAWINGS:
            return drawing_shape(path) or (1.4, 0)
        with Image.open(path) as image:
            return round(min(3.2, max(0.5, image.width / image.height)), 3), image.width
    except OSError:
        return 1.4, 0


def image_ratio(base, src):
    """Width over height of a picture on the website, so a collage has its place before the pictures load."""
    return image_shape(posixpath.normpath("/" + re.sub(r"^(\.\./)+", "", base) + src).lstrip("/"))[0]


def collage_size(images, base, rows, width=6.7):
    """How many pictures fill `rows` rows of a collage that is `width` times as wide as a row is high."""
    if not rows:
        return len(images)
    row, used = 1, 0
    for number, image in enumerate(images):
        ratio = image_ratio(base, image["src"])
        if used and used + ratio > width:
            row, used = row + 1, 0
            if row > rows:
                return number
        used += ratio + .06  # the gap
    return len(images)


def movie_pieces(pieces, root, address=None):
    """What a card on Movies opens, for js/academics/movies.js. `address` finds the encrypted files of the private page."""
    found = []
    for piece in pieces:
        if piece.sketch:
            what = {"sketch": f"{root}teaching/{piece.sketch}"}
        elif piece.kind != "image":
            what = {"movie": address(piece.src) if address else piece.src}
        else:
            what = {"picture": piece.src}
        found.append({"title": piece.name, **{k: getattr(piece, k) for k in ("library", "code") if getattr(piece, k)}, **what})
    return found


def is_original(path):
    return posixpath.normpath(path).startswith(ORIGINALS)


def for_visitors(images):
    """Without the addresses of the originals."""
    return [{key: value for key, value in image.items() if key in ("src", "caption", "label")} for image in images]


def static_path(path, relative_to=""):
    return path.relative_to(MEDIA_DIR / relative_to).as_posix()


# One function per kind of upload. Each stores the file, makes the smaller versions
# and returns the values to keep in the database.

def plain_image(upload, folder="images"):
    return {"path": static_path(store(upload, folder, IMAGES))}


def document(upload, folder="docs"):
    return {"path": static_path(store(upload, folder, PDFS))}


def figure(upload):
    """A plot (picture or PDF): the original, a web version and a card thumbnail."""
    original = store(upload, "research/paper-figures-full", IMAGES | PDFS)
    with open_image(original) as image:
        name = f"{original.stem}.webp"
        webp(image, MEDIA_DIR / "research/paper-figures-web" / name, 1600)
        webp(image, MEDIA_DIR / "research/paper-figures-thumb" / name, 720)
    return {"path": f"paper-figures-web/{name}", "full": static_path(original, "research")}


def diagram(upload):
    """A drawing for the page of a project, kept as it is: an SVG is sharp at every size."""
    return {"path": static_path(store(upload, "research/diagrams", IMAGES | DRAWINGS), "research")}


def paper_figure(image, paper, name, kind="papers"):
    """A figure cut out of a paper: a web version and a thumbnail in media/papers/<paper>/. Talks have theirs in talks/."""
    folder = MEDIA_DIR / kind / paper
    webp(image, folder / f"{name}.webp", 1600)
    webp(image, folder / "thumb" / f"{name}.webp", 480)
    return static_path(folder / f"{name}.webp")


def paper_plot(upload):
    """The same for a figure uploaded by hand."""
    original = store(upload, "papers/uploads", IMAGES | PDFS)
    with open_image(original) as image:
        return {"path": paper_figure(image, "uploads", original.stem)}


def talk_pdf(upload):
    """The PDF of a talk. Visitors only see its slides, which extra_utils/talks.py makes."""
    return {"path": static_path(store(upload, "talks/originals", PDFS))}


# Two pictures merged into one.

def stored_image(name):
    """A picture of the website. On github.io it is not in the memory of the program, so it is fetched."""
    path = MEDIA_DIR / name
    if BROWSER and path.is_file() and not path.stat().st_size:
        from extra_utils.browser import fetch
        try:
            return Image.open(io.BytesIO(fetch(f"/{quote(name)}"))).convert("RGB")
        except OSError as error:
            raise MediaError(f"{name} could not be read") from error
    if not path.is_file():
        raise MediaError(f"there is no file {name}")
    with open_image(path) as image:
        if "A" in image.getbands():  # clear parts are white, as on the page
            image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
        return image.convert("RGB")


def next_to_each_other(first, second, gap=24):
    """(picture, True) with the second one to the right, or (picture, False) with it below when that is less wide."""
    one, two = stored_image(first), stored_image(second)
    beside = one.width / one.height + two.width / two.height < 3.4
    if beside:
        height = max(one.height, two.height)
        one, two = (i.resize((max(1, round(i.width * height / i.height)), height)) for i in (one, two))
        both, at = Image.new("RGB", (one.width + gap + two.width, height), "white"), (one.width + gap, 0)
    else:
        width = max(one.width, two.width)
        one, two = (i.resize((width, max(1, round(i.height * width / i.width)))) for i in (one, two))
        both, at = Image.new("RGB", (width, one.height + gap + two.height), "white"), (0, one.height + gap)
    both.paste(one, (0, 0))
    both.paste(two, at)
    return both, beside


def _free_name(folder):
    return free_path(MEDIA_DIR / folder / "merged.webp").stem


def merged_figure(image):
    return paper_figure(image, "merged", _free_name("papers/merged"))


def merged_plot(image):
    """For a project: like figure()."""
    name = _free_name("research/paper-figures-web")
    for folder, size in (("full", 4000), ("web", 1600), ("thumb", 720)):
        webp(image, MEDIA_DIR / f"research/paper-figures-{folder}" / f"{name}.webp", size)
    return {"src": f"paper-figures-web/{name}.webp", "full": f"paper-figures-full/{name}.webp"}


def merged_artwork(image):
    """For Arts / Gallery: like artwork()."""
    name = _free_name("images/gallery/display")
    for folder, size in (("full", 4000), ("display", 1800)):
        webp(image, MEDIA_DIR / f"images/gallery/{folder}" / f"{name}.webp", size)
    return {"src": f"images/gallery/display/{name}.webp", "full": f"images/gallery/full/{name}.webp"}


def artwork(upload):
    """An artwork: the original for the full-size view and a lighter one for the gallery."""
    original = store(upload, "images/gallery/full", IMAGES)
    display = MEDIA_DIR / "images/gallery/display" / f"{original.stem}.webp"
    with open_image(original) as image:
        webp(image, display, 1800)
    return {"path": static_path(display), "full": static_path(original)}


def movie_item(upload):
    """A sketch or a movie. Pictures get a square thumbnail; movies are converted and get a poster."""
    original = store(upload, "teaching/movies/Images", IMAGES | movies.VIDEOS)
    slug = re.sub(r"[^a-z0-9]+", "-", original.stem.lower()).strip("-")
    thumbs = MEDIA_DIR / "teaching/movies/thumbs"
    if original.suffix in IMAGES:
        with open_image(original) as image:
            webp(ImageOps.fit(image, (420, 420)), thumbs / "images" / f"{slug}.webp", 420)
        return {"path": static_path(original, "teaching/movies")}

    movie, poster = free_path(original.with_suffix(".mp4")), free_path(thumbs / "videos" / f"{slug}.webp")
    loop = free_path(MEDIA_DIR / "teaching/movies/loops" / f"{slug}.mp4")
    try:
        movies.make_streamable(original, movie)
        movies.make_poster(movie, poster)
        movies.make_loop(movie, loop)
    except movies.MovieError as error:
        movie.unlink(missing_ok=True)
        raise MediaError(str(error)) from error
    finally:
        original.unlink()  # only the converted copy belongs on the website
    return {"path": static_path(movie, "teaching/movies"), "thumb": static_path(poster, "teaching/movies"),
            "loop": static_path(loop, "teaching/movies")}


def private_movie(upload):
    """The same for the private page: nothing of it may ever lie in media/, which is public."""
    name = secure_filename(re.sub(r"\s+", "-", upload.filename))
    if Path(name).suffix.lower() not in movies.VIDEOS:
        raise MediaError(f"use one of {', '.join(sorted(movies.VIDEOS))}")
    PRIVATE_DIR.mkdir(exist_ok=True)
    movie = free_path(PRIVATE_DIR / f"{Path(name).stem}.mp4")
    original = movie.with_suffix(f".original{Path(name).suffix.lower()}")
    poster, loop = movie.with_suffix(".webp"), movie.with_suffix(".loop.mp4")
    upload.save(original)
    try:
        movies.make_streamable(original, movie)
        movies.make_poster(movie, poster)
        movies.make_loop(movie, loop)
        if movie.stat().st_size > MAX_FILE_BYTES:
            raise MediaError("the movie is too long for GitHub")
    except (movies.MovieError, MediaError) as error:
        for path in (movie, poster, loop):
            path.unlink(missing_ok=True)
        raise MediaError(str(error)) from error
    finally:
        original.unlink(missing_ok=True)
    return {"path": movie.name, "thumb": poster.name, "loop": loop.name}


SKETCH_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, noimageindex">
<title>{title}</title>
<link rel="stylesheet" href="../sketch.css">
</head>
<body>
<script src="../../../vendor/p5/p5.min.js"></script>
<script src="{script}"></script>
</body>
</html>
"""


def sketch(upload):
    """A p5.js sketch: one .js file, which gets a page of its own to run in."""
    script = store(upload, "teaching/sketches/uploads", {".js"})
    folder = free_path(MEDIA_DIR / "teaching/sketches" / re.sub(r"[^a-z0-9]+", "-", script.stem.lower()).strip("-"))
    folder.mkdir()
    script.rename(folder / "sketch.js")
    page = folder / "index.html"
    page.write_text(SKETCH_PAGE.format(title=folder.name.replace("-", " ").title(), script="sketch.js"), "utf-8")
    return {"path": static_path(page, "teaching")}


def movie_loop(upload):
    """A screen recording of a sketch, made small enough to play by itself."""
    original = store(upload, "teaching/movies/loops", movies.VIDEOS)
    loop = free_path(original.with_suffix(".mp4"))
    try:
        movies.make_loop(original, loop)
    except movies.MovieError as error:
        raise MediaError(str(error)) from error
    finally:
        original.unlink()
    return {"path": static_path(loop, "teaching/movies")}


def movie_thumb(upload):
    original = store(upload, "teaching/movies/thumbs/videos", IMAGES)
    return {"path": static_path(original, "teaching/movies")}


def note(upload):
    """Lecture notes: the PDF, a cover and its next three pages for the card."""
    pdf = store(upload, "docs", PDFS)
    slug = re.sub(r"[^a-z0-9]+", "-", pdf.stem.lower()).strip("-")
    folder = MEDIA_DIR / "images/pdf-previews"
    with pdf_reader().open(pdf) as opened:
        pages = min(4, len(opened))
    for number in range(pages):
        name = f"{slug}-cover.jpg" if number == 0 else f"{slug}-page-{number + 1}.jpg"
        page_image(pdf, number, 900 if number == 0 else 520).save(folder / name, "JPEG", quality=85)
    return {"path": static_path(pdf), "preview": slug}
