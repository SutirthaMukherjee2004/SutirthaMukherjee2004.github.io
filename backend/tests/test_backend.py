"""End-to-end checks of the admin, the API and publishing, on a throwaway copy of the project.

    python -m unittest discover tests
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from base64 import b64decode
from datetime import date
from pathlib import Path
from unittest import mock
from urllib.parse import unquote
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent.parent
WORK = Path(tempfile.mkdtemp(prefix="website-test-"))
shutil.copytree(SOURCE, WORK, dirs_exist_ok=True,
                ignore=shutil.ignore_patterns(".git", ".venv", "instance", "dist", "__pycache__"))
if (SOURCE / "instance/small.json").exists():  # the small pictures are copied too, so they need not be made again
    (WORK / "instance").mkdir()
    shutil.copy2(SOURCE / "instance/small.json", WORK / "instance")
site = json.loads((WORK / "data/site.json").read_text())
(WORK / "data/site.json").write_text(json.dumps(site | {"private": False, "auto_publish": False}))
os.environ.update(ADMIN_EMAIL="me@example.org", ADMIN_PASSWORD="correct horse", PAGES_REMOTE=str(WORK / "pages.git"))
sys.path.insert(0, str(WORK))
os.chdir(WORK)

import pymupdf  # noqa: E402
from cryptography.exceptions import InvalidTag  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
from PIL import Image  # noqa: E402

import config  # noqa: E402
from app import app  # noqa: E402
from extra_utils import arxiv, media, publish, sealed, undo  # noqa: E402
from extra_utils.movies import ffmpeg, probe  # noqa: E402
from extra_utils.sidebars import menu_of  # noqa: E402
from extra_utils.sync import dump_data  # noqa: E402
from freeze import freeze  # noqa: E402
from models import Page, Publication, Setting, db  # noqa: E402
from sections import SECTIONS  # noqa: E402

assert config.BASE_DIR == WORK, "the tests must never touch the real data"
MEDIA = WORK / "media"
API = "/api/v1"


def tearDownModule():
    if publish._timer:  # a change near the end may still be waiting to be published
        publish._timer.cancel()
        publish._timer.join()
    shutil.rmtree(WORK)


def picture(size=(2400, 1200)):
    data = io.BytesIO()
    Image.new("RGB", size, "navy").save(data, "PNG")
    data.seek(0)
    return data


class Backend(unittest.TestCase):
    def setUp(self):
        self.visitor = app.test_client()
        self.admin = app.test_client()
        self.post("/login", email="me@example.org", password="correct horse")

    def post(self, url, **form):
        return self.admin.post(url, data=form, content_type="multipart/form-data", follow_redirects=True)

    def page(self, url):
        response = self.visitor.get(url)
        self.assertEqual(response.status_code, 200, url)
        return response.get_data(as_text=True)

    def api(self, name):
        return self.visitor.get(f"{API}/{name}").get_json()

    # --- data -----------------------------------------------------------------------------

    def test_database_and_files_hold_the_same(self):
        before = {p: p.read_bytes() for p in (WORK / "data").rglob("*") if p.is_file()}
        with app.app_context():
            dump_data()
        after = {p: p.read_bytes() for p in (WORK / "data").rglob("*") if p.is_file()}
        for path in before:
            if path.suffix == ".json":
                self.assertEqual(json.loads(before[path]), json.loads(after[path]), path.name)
            else:
                self.assertEqual(before[path], after[path], path.name)
        self.assertEqual(set(before), set(after))

    # --- access ---------------------------------------------------------------------------

    def test_admin_needs_login(self):
        for url in ("/admin/text", "/admin/publications", "/admin/settings", "/export/publications"):
            self.assertIn("/login", self.visitor.get(url).headers.get("Location", ""), url)
        for method, url in (("post", "publications"), ("put", "content/home"), ("delete", "publications/x")):
            self.assertEqual(getattr(self.visitor, method)(f"{API}/{url}", json={}).status_code, 401, url)
        self.assertEqual(self.visitor.post("/admin/publications/1/delete").status_code, 302)
        self.assertEqual(len(self.api("publications")), len(self.api("publications.json")))

    def test_login_cookie_is_protected(self):
        login = {"email": "me@example.org", "password": "correct horse"}
        cookie = app.test_client().post("/login", data=login).headers["Set-Cookie"]
        for part in ("HttpOnly", "SameSite=Lax", "Expires="):
            self.assertIn(part, cookie)
        self.assertEqual(self.admin.get("/admin/text").headers["Cache-Control"], "no-store")
        forged = app.test_client()
        forged.set_cookie("website_admin", cookie.split("=", 1)[1].split(";")[0][:-3] + "abc")
        self.assertEqual(forged.get("/admin/text").location, "/login")
        self.admin.get("/logout")
        self.assertEqual(self.admin.get("/admin/text").location, "/login")

    def test_every_admin_page_opens(self):
        from sections import SECTIONS
        urls = ["saved", "status", "text", "text/1", "settings", "statistics", "backups", "publish"]
        urls += [f"{key}{end}" for key in SECTIONS for end in ("", "/new", "/1/edit") if (key, end) != ("news", "/1/edit")]
        for url in urls:
            self.assertEqual(self.admin.get(f"/admin/{url}").status_code, 200, url)
        for key in SECTIONS:
            self.assertEqual(self.admin.get(f"/export/{key}").status_code, 200, key)
        self.assertEqual(self.admin.get("/account").status_code, 200)

    def test_owner_chooses_a_password_once_and_edits_on_the_page(self):
        from extra_utils import accounts
        accounts.PASSWORD_FILE.write_text("me@example.org\ncorrect horse\n")
        first = app.test_client()
        self.assertIn("Choose your password", first.get("/setup/correct horse").get_data(as_text=True))
        self.assertEqual(first.get("/setup/guess").location, "/login")
        first.post("/setup/correct horse", data={"password": "my own password", "again": "different"})
        self.assertEqual(self.visitor.post("/login", data={"password": "my own password"}).status_code, 200)
        first.post("/setup/correct horse", data={"password": "too short", "again": "too short"})
        self.assertEqual(app.test_client().post("/login", data={"password": "too short"}).status_code, 200)
        self.assertEqual(first.post("/setup/correct horse", data={"password": "my own password",
                                                                  "again": "my own password"}).location, "/")
        self.assertEqual(app.test_client().get("/setup/correct horse").location, "/login")
        for url, wanted in (("/index.html", ["experience/new", "publications/new", "research/new", "experience/1/edit"]),
                            ("/research/research_axion.html", ["figures/new", "figures/"]),
                            ("/teaching/movies/index.html", ["gallery-items/new", "gallery-items/1/edit"])):
            page = first.get(url).get_data(as_text=True)
            for part in wanted:
                self.assertIn(f'data-popup="/admin/{part}', page)
            self.assertNotIn("data-popup", self.page(url))
        saved = first.post("/admin/education/new?popup=1", data={"degree": "PhD", "institute": "TIFR"})
        self.assertEqual(saved.location, "/admin/saved")
        with app.app_context():
            accounts.change_password(accounts.User.query.first(), "correct horse")

    def test_wrong_passwords_lock_the_address(self):
        attacker = {"REMOTE_ADDR": "10.0.0.9"}
        for _ in range(10):
            self.visitor.post("/login", data={"email": "me@example.org", "password": "guess"}, environ_base=attacker)
        self.visitor.post("/login", data={"email": "me@example.org", "password": "correct horse"},
                          environ_base=attacker)
        self.assertEqual(self.visitor.get("/admin/text").status_code, 302)

    # --- adding things --------------------------------------------------------------------

    def test_publication(self):
        count = len(self.api("publications"))
        self.post("/admin/publications/new", title="A New Paper on Halos", authors="S. Mukherjee", year="2027",
                  citations="4", pdf_file=(io.BytesIO(b"%PDF broken"), "x.pdf"))
        self.assertEqual(len(self.api("publications")), count, "a damaged PDF must be refused")
        self.post("/admin/publications/new", title="A New Paper on Halos", authors="S. Mukherjee", year="2027",
                  citations="4")
        self.assertEqual(self.api("publications")[0]["id"], "a-new-paper-on-halos")
        self.assertIn("A New Paper on Halos", self.page("/publications.html"))
        self.assertEqual(self.api("publications/stats")["years"][-1]["year"], 2027)
        self.assertIn("A New Paper", (WORK / "data/publications.json").read_text())
        page = self.post("/admin/publications/new", title="No year", authors="x", year="soon")
        self.assertIn("four digits", page.get_data(as_text=True))

    def test_research_project_brings_its_page_menu_and_figures(self):
        self.post("/admin/research/new", title="Stellar Streams", category="Thesis", summary="<p>About streams.</p>")
        url = "research/research_stellar_streams.html"
        self.assertIn('data-topic="stellar-streams"', self.page(f"/{url}"))
        self.assertIn(url, self.page("/index.html"))
        self.assertIn(url, self.page("/sitemap.xml"))
        topic = next(row for row in self.admin.get("/admin/research").get_data(as_text=True).split("<tr>")
                     if "Stellar Streams" in row)
        number = topic.split("/admin/research/")[1].split("/")[0]
        self.post(f"/admin/figures/new?scope={number}", caption="A stream", src_file=(picture(), "my plot.png"))
        plot = self.admin.get(f"{API}/research/stellar-streams").get_json()["plots"][0]
        self.assertEqual(plot, {"src": "paper-figures-web/my-plot.webp", "full": "paper-figures-full/my-plot.png",
                                "caption": "A stream"})
        self.assertEqual(Image.open(MEDIA / "research/paper-figures-thumb/my-plot.webp").size, (720, 360))
        self.post(f"/admin/research/{number}/delete")
        self.assertEqual(self.visitor.get(f"/{url}").status_code, 404)
        self.assertNotIn(url, self.page("/index.html") + self.page("/sitemap.xml"))

    def test_a_project_shows_people_relevant_papers_and_a_diagram(self):
        drawing = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 200"><path d="M0 0h9"/></svg>'
        self.post("/admin/research/new", title="Drawn Project", category="Thesis", diagram_file=(io.BytesIO(drawing), "Flow chart.svg"),
                  collaborators="A. One | IIT <Bombay>\nB. Two | TIFR", diagram_caption="All steps", diagram_text="<p>Word for word.</p>",
                  relevant="Fattahi et al. (2016) | The project | MNRAS | 1507.03643\nX (2020) | Bad link | | javascript:alert(1)")
        project = self.admin.get(f"{API}/research/drawn-project").get_json()
        self.assertEqual(project["diagram"], "diagrams/Flow-chart.svg")
        page = self.page("/research/research_drawn_project.html")
        for text in ("<b>A. One</b> <span>IIT &lt;Bombay&gt;</span>", "<b>B. Two</b>", 'href="https://arxiv.org/abs/1507.03643"', "Bad link",
                     'src="../research/diagrams/Flow-chart.svg"', "--r:1.5", "All steps", "<p>Word for word.</p>"):
            self.assertIn(text, page)
        self.assertNotIn("javascript:alert", page)
        listed = self.page("/research.html").split('id="drawn-project"')[1].split("</section>")[0]
        self.assertTrue("A. One" in listed and "The project" in listed)
        # Two projects made one: nobody and no paper twice, and the second diagram becomes a figure.
        self.post("/admin/research/new", title="Other Project", category="Thesis", collaborators="B. Two | TIFR\nC. Three | MPP",
                  relevant=project["relevant"], diagram_file=(io.BytesIO(drawing), "other.svg"), diagram_caption="Other steps")
        both = self.admin.post(f"{API}/research/drawn-project/merge", json={"with": "other-project"}).get_json()
        self.assertEqual(both["collaborators"], "A. One | IIT <Bombay>\nB. Two | TIFR\nC. Three | MPP")
        self.assertEqual((both["relevant"], both["diagram"], both["diagram_caption"]), (project["relevant"], project["diagram"], "All steps"))
        self.assertEqual([(p["src"], p["caption"]) for p in both["plots"]], [("diagrams/other.svg", "Other steps")])
        self.admin.delete(f"{API}/research/drawn-project")

    def test_a_drawing_holds_nothing_but_a_drawing(self):
        for bad in ("<script>alert(1)</script>", '<path onload="x()"/>', '<image href="https://x.org/a.png"/>', "<foreignObject/>",
                    '<a href="java&#115;cript:x()"/>', "<style>@import 'x'</style>", '<path style="fill:url(//x.org/a)"/>'):
            path = MEDIA / "research/diagrams/bad.svg"
            path.parent.mkdir(exist_ok=True)
            path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3 2">{bad}</svg>')
            with self.assertRaises(media.MediaError, msg=bad):
                media.check(path)
        path.write_text("no drawing")
        self.assertRaises(media.MediaError, media.check, path)
        path.unlink()
        for name in ("rotation-curve-workflow", "catalogue-merging"):
            media.check(MEDIA / f"research/diagrams/{name}.svg")

    def test_institutes_stand_in_brackets_behind_each_author(self):
        paper = Publication(authors='A. One, <span class="me">S. Two</span>, B. Three', affiliations="A. One, S. Two | TIFR\nS. Two | IIT <B>\nC. Four | MPP")
        text = re.sub(r"<span class=\"author-place\">|(?<=\))</span>", "", str(paper.authors_with_institutes).replace("\u00a0", " "))
        self.assertEqual(text, 'A. One (TIFR), <span class="me">S. Two</span> (TIFR; IIT &lt;B&gt;), B. Three (C. Four: MPP)')
        self.assertEqual(str(Publication(authors="A. One").authors_with_institutes), "A.\u00a0One")
        self.assertIn('class="author-place"', self.page("/index.html"))

    def test_the_histogram_is_only_on_the_publications_page(self):
        home, page = self.page("/index.html"), self.page("/publications.html")
        self.assertNotIn("pub-histo", home + self.page("/js/home/index.js"))
        self.assertIn("Cumulative citations", home)
        self.assertIn('class="pub-histogram"', page)

    def test_one_change_reaches_every_page(self):
        row = next(r for r in self.admin.get("/admin/research").get_data(as_text=True).split("<tr>")
                   if "Surface Density of the Milky Way" in r)
        number = row.split("/admin/research/")[1].split("/")[0]
        topic = self.admin.get(f"{API}/research/surface-density").json
        self.assertEqual(self.admin.put(f"{API}/research/surface-density",
                                        json={"title": "Renamed Everywhere"}).status_code, 200, number)
        for page in self.api("pages"):
            if "navigation" in (text := self.page("/" + page["url"])):
                self.assertNotIn("Surface Density of the Milky Way</a>", text, page["url"])
        for url in ("/index.html", "/arts.html", "/comics.html", "/research.html", "/research/research_jets.html"):
            self.assertIn("Renamed Everywhere", self.page(url), url)
        self.admin.put(f"{API}/research/surface-density", json={"title": topic["title"]})

        self.post("/admin/settings", title="S. M. Test", institute_name="New Institute", institute_href="https://x.org/")
        for page in self.api("pages"):
            if not page["url"].startswith("tools/"):
                text = self.page("/" + page["url"])
                self.assertIn("S. M. Test", text, page["url"])
                self.assertNotIn("<h1>Sutirtha Mukherjee</h1>", text, page["url"])
                self.assertIn(f"Last updated {date.today():%-d %B %Y}", text, page["url"])
        self.assertEqual(self.page("/index.html").count("New Institute"), 2)
        self.post("/admin/settings", title="Sutirtha Mukherjee", institute_name="TIFR", institute_href="https://x.org/")

    def test_note_gets_cover_and_pages(self):
        import pymupdf
        pdf = pymupdf.open()
        for number in range(3):
            pdf.new_page().insert_text((72, 72), f"Page {number}")
        self.post("/admin/notes/new", title="Lecture on Halos", pdf_file=(io.BytesIO(pdf.tobytes()), "halos.pdf"))
        self.assertIn('"headline": "Lecture on Halos"', self.page("/teaching/lecture_canary.html"))
        self.assertIn("pdf-previews/halos-cover.jpg", self.page("/teaching/lecture_canary.html"))
        self.assertTrue((MEDIA / "images/pdf-previews/halos-page-3.jpg").exists())

    def test_movie_is_converted_and_gets_a_poster(self):
        source = WORK / "old.avi"
        ffmpeg("-f", "lavfi", "-i", "testsrc=duration=2:size=1920x1080:rate=10", "-c:v", "mpeg4", source)
        self.post("/admin/gallery-items/new?scope=animation", title="Test run",
                  src_file=(io.BytesIO(source.read_bytes()), "old.avi"))
        item = self.api("gallery")["animations"][-1]
        self.assertEqual(item["src"], "Images/old.mp4")
        self.assertEqual(probe(MEDIA / "teaching/movies/Images/old.mp4")[1], ("h264", "yuv420p"))
        self.assertTrue((MEDIA / "teaching/movies" / item["thumb"]).exists())
        self.assertFalse((MEDIA / "teaching/movies/Images/old.avi").exists())
        self.assertLess((MEDIA / "teaching/movies" / item["loop"]).stat().st_size, 200_000)
        self.post("/admin/gallery-items/new?scope=image", title="Circles", src_file=(picture(), "circles.png"),
                  sketch_file=(io.BytesIO(b"function setup() {}"), "My circles.js"))
        self.assertEqual(self.api("gallery")["images"][-1]["sketch"], "sketches/my-circles/index.html")
        self.assertIn("sketch.js", self.page("/teaching/sketches/my-circles/index.html"))
        html = self.page("/teaching/movies/index.html")
        self.assertIn(f'data-loop="{item["loop"]}"', html)
        self.assertNotIn(f'href="{item["src"]}"', html)  # movies play on the page, they are not offered as files

    def test_private_page_is_encrypted_and_opens_with_the_password(self):
        source = WORK / "secret film.mp4"
        ffmpeg("-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=10", source)
        self.post("/admin/private-movies/new", title="Hidden title",
                  src_file=(io.BytesIO(source.read_bytes()), "secret film.mp4"))
        self.assertIn("Hidden title", self.admin.get("/private.html").get_data(as_text=True))
        self.assertEqual(self.admin.get("/private/secret-film.mp4").status_code, 200)
        self.assertNotIn("Hidden title", self.page("/private.html"))
        self.assertIn("/login", self.visitor.get("/private/secret-film.mp4").headers["Location"])
        for name in ("gallery", "gallery-items", "private-movies", "pages"):
            self.assertNotIn("Hidden title", self.visitor.get(f"{API}/{name}").get_data(as_text=True))
        self.assertFalse(list(MEDIA.rglob("secret-film*")))

        freeze(app)
        for path in config.DIST_DIR.rglob("*"):  # what everybody can download from GitHub
            self.assertNotIn("secret-film", path.name)
            if path.suffix in (".html", ".json", ".xml", ".txt", ".js"):
                text = path.read_text(encoding="utf-8")
                self.assertFalse("Hidden title" in text or "secret-film" in text, path)
        lock = json.loads((config.DIST_DIR / "vault/lock.json").read_text())

        def opened(password):
            """What static/js/vault/crypto.js does in the browser."""
            wrapped = b64decode(lock["wrapped"])
            typed = hashlib.pbkdf2_hmac("sha256", password.encode(), b64decode(lock["salt"]), lock["iterations"])
            return AESGCM(AESGCM(typed).decrypt(wrapped[:12], wrapped[12:], None))

        with self.assertRaises(InvalidTag):
            opened("wrong password")
        key = opened("correct horse")
        data = (config.DIST_DIR / "vault/index.bin").read_bytes()
        files = json.loads(key.decrypt(data[:12], data[12:], b"index"))["files"]

        def contents(path):
            entry = files[path]
            sealed, out = (config.DIST_DIR / entry["b"]).read_bytes(), b""
            for number, at in enumerate(range(0, len(sealed), 2 ** 20 + 28)):
                piece = sealed[at:at + 2 ** 20 + 28]
                out += key.decrypt(piece[:12], piece[12:], f"{entry['b']}|{number}|{entry['n']}".encode())
            return out

        page = contents("private.html").decode()
        self.assertTrue("Hidden title" in page and "owner-bar" in page)
        self.assertEqual(contents("private/secret-film.mp4"), (config.PRIVATE_DIR / "secret-film.mp4").read_bytes())
        self.assertFalse([n for n in ZipFile(io.BytesIO(contents("vault/code.zip"))).namelist() if "instance" in n or ".db" in n])

    def test_artwork_news_experience_and_course(self):
        self.post("/admin/artworks/new", title="Night sky", src_file=(picture(), "sky.png"))
        self.assertIn("images/gallery/display/sky.webp", self.page("/arts.html"))
        self.assertIn("Night sky", self.page("/arts.html"))
        self.post("/admin/news/new", title="Talk at ASI", date="1 January 2027", text="<p>Slides soon.</p>")
        self.assertIn("Talk at ASI", self.page("/whatsnew.html"))
        self.post("/admin/experience/new", title="PhD student", organisation="TIFR", logo="images/tifr.png")
        self.assertIn("PhD student", self.page("/index.html"))
        self.post("/admin/courses/new?scope=iiser", id="PHY999", name="Dark Matter", type="physics", semester="8")
        links = self.api("journey/graph")["links"]
        self.assertIn({"source": "sem8", "target": "PHY999", "strength": 1}, links)

    def test_text_settings_order_and_restore(self):
        text = self.api("content/home")
        first = self.api("publications")[0]["id"]
        self.assertEqual(self.admin.put(f"{API}/content/home", json={"home-bio-1": "Hello there"}).status_code, 200)
        self.assertIn("Hello there", self.page("/index.html"))
        self.post("/admin/publications/1/move/down")
        backup = self.admin.get("/admin/backups").get_data(as_text=True).split('name="name" value="')[2].split('"')[0]
        self.post("/admin/backups", name=backup)
        self.assertEqual(self.api("content/home"), text)
        self.assertEqual(self.api("publications")[0]["id"], first)

    # --- API ------------------------------------------------------------------------------

    def test_api_create_change_delete(self):
        script = app.test_client()
        login = {"auth": ("me@example.org", "correct horse")}
        made = script.post(f"{API}/publications", json={"title": "API paper", "authors": "me", "year": "2026"}, **login)
        self.assertEqual((made.status_code, made.get_json()["id"]), (201, "api-paper"))
        changed = script.put(f"{API}/publications/api-paper", json={"citations": 9}, **login).get_json()
        self.assertEqual((changed["citations"], changed["title"]), (9, "API paper"))
        self.assertEqual(script.put(f"{API}/publications/api-paper", json={"title": ""}, **login).status_code, 400)
        self.assertEqual(script.post(f"{API}/publications", json={"title": "x"}, **login).status_code, 400)
        self.assertEqual(script.delete(f"{API}/publications/api-paper", **login).status_code, 204)
        self.assertEqual(self.visitor.get(f"{API}/publications/api-paper").status_code, 404)

    # --- search engines and publishing ----------------------------------------------------

    def test_every_page_has_the_same_frame(self):
        """Header, navigation bar and footer may differ only in the marked entry and in ../"""
        frames, sidebars = set(), {}
        for page in self.visitor.get(f"{API}/pages.json").json:
            text = self.visitor.get("/" + page["url"]).get_data(as_text=True)
            for tag in ("header class=\"site-header", "footer class=\"site-footer", "main"):
                self.assertEqual(text.count("<" + tag), 1, page["url"])
            header = text[text.index("<header class=\"site-header"):text.index("</header>")]
            footer = re.sub(r'<div class="page-note">.*?</div>', "", text[text.index("<footer class=\"site-footer"):
                                                                          text.index("</footer>")], flags=re.S)
            frames.add(re.sub(r'\.\./| aria-current="page"| active|( class="")|\bactive\b|\s+', "", header + footer)
                       .replace('class=""', ""))
            sidebars[page["url"]] = "site-sidebar" in text
        self.assertEqual(len(frames), 1)
        self.assertEqual([url for url, found in sidebars.items() if not found],
                         ["index.html", "tools/calendar-preview.html"])

    def test_paper_from_arxiv(self):
        pdf = pymupdf.open()
        page = pdf.new_page()
        page.draw_rect(pymupdf.Rect(80, 100, 280, 240), fill=(0, 0, 1))
        page.insert_text((80, 270), "Figure 1: A blue box.")
        feed = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:x="http://arxiv.org/schemas/atom"><entry>
            <id>http://arxiv.org/abs/2601.00001v2</id><published>2026-01-02T00:00:00Z</published>
            <title>Dark \\textit{matter} in
            $\\alpha$ boxes</title><author><name>Sutirtha Mukherjee</name></author><author><name>J. K. Jain</name></author>
            <x:primary_category term="hep-ph"/></entry></feed>"""
        inspire = {"hits": {"hits": [{"metadata": {"control_number": 77, "citation_count": 5,
                                                   "arxiv_eprints": [{"value": "2601.00001"}]}}]}}

        def fetch(url, tries=3):
            return pdf.tobytes() if "/pdf/" in url else json.dumps(inspire) if "inspirehep" in url else feed

        with mock.patch.object(arxiv, "fetch", fetch):
            self.assertIn("Dark matter in α boxes", self.admin.get("/admin/arxiv").get_data(as_text=True))
            self.assertEqual(self.visitor.post(f"{API}/arxiv", json={"id": "2601.00001"}).status_code, 401)
            before = len(self.visitor.get(f"{API}/publications.json").json)
            for _ in range(2):  # the second time nothing is doubled
                self.post("/admin/arxiv", number="https://arxiv.org/abs/2601.00001v2")
        papers = self.visitor.get(f"{API}/publications.json").json
        self.assertEqual(len(papers), before + 1)
        self.assertEqual(papers[0]["authors"], '<span class="me">S. Mukherjee</span>, J. K. Jain')
        self.assertEqual((papers[0]["citations"], papers[0]["year"]), (5, "2026"))
        self.assertEqual(papers[0]["figures"][0]["caption"], "A blue box.")
        figure = papers[0]["figures"][0]["src"]
        self.assertTrue((MEDIA / figure).is_file())
        self.assertIn(figure, self.visitor.get("/publications.html").get_data(as_text=True))
        self.assertIn("Disallow: /*.webp", self.visitor.get("/robots.txt").get_data(as_text=True))

    def test_abstract_and_figures_of_a_paper_outside_arxiv(self):
        pdf = pymupdf.open()
        cover = pdf.new_page()
        cover.insert_text((80, 100), "Abstract")
        cover.insert_text((80, 120), "We study a <very> blue box.")
        page = pdf.new_page()
        page.draw_rect(pymupdf.Rect(80, 100, 280, 240), fill=(0, 0, 1))
        page.insert_text((80, 270), "Figure 2.1: A blue box.")
        page.insert_image(pymupdf.Rect(80, 400, 380, 600), stream=picture().getvalue())  # has no caption
        with mock.patch.object(arxiv, "inspire_records", lambda: []):  # adding the PDF is enough
            page = self.post("/admin/publications/new", title="A Thesis", authors="S. Mukherjee", year="2026",
                             pdf_file=(io.BytesIO(pdf.tobytes()), "thesis.pdf")).get_data(as_text=True)
            self.assertIn("Taken from the PDF: abstract, 2 figures", page)
            with app.app_context():
                number = Publication.query.filter_by(title="A Thesis").one().id
            self.assertIn("Nothing new was found", self.post(f"/admin/publications/{number}/complete").get_data(as_text=True))
        paper = next(p for p in self.api("publications") if p["title"] == "A Thesis")
        self.assertEqual([f.get("label") for f in paper["figures"]], ["2.1", None])
        html = self.page("/publications.html")
        self.assertIn("We study a &lt;very&gt; blue box.", html)
        self.assertIn(paper["figures"][1]["src"], html)
        self.assertNotIn("Citations:", html + self.page("/index.html"))

    def test_talk_is_taken_apart(self):
        pdf = pymupdf.open()
        cover = pdf.new_page(width=720, height=405)
        cover.insert_text((60, 120), "Dark Matter in Boxes", fontsize=30)
        cover.insert_text((60, 200), "Some conference, 5 Aug 2026", fontsize=12)
        page = pdf.new_page(width=720, height=405)
        page.insert_text((60, 40), "Results")
        page.insert_image(pymupdf.Rect(80, 100, 480, 300), stream=picture().getvalue())
        self.post("/admin/talks/new", pdf_file=(io.BytesIO(pdf.tobytes()), "my slides.pdf"), project="madmax-axion",
                  affiliations="S. Mukherjee, A. Else | An Institute\nA. Else | Another one")
        talk = self.admin.get(f"{API}/talks").get_json()[0]
        self.assertEqual((talk["title"], talk["date"]), ("Dark Matter in Boxes", "5 August 2026"))
        self.assertEqual([f.get("label") for f in talk["figures"]], ["1", "2", None])
        self.assertTrue(all((MEDIA / f["src"]).is_file() for f in talk["figures"]))
        self.assertNotIn("pdf", self.api("talks")[0])  # visitors see the slides only
        self.assertEqual([c.get(f"/{talk['pdf']}").status_code for c in (self.visitor, self.admin)], [403, 200])
        for url in ("/teaching/works.html", "/research/research_axion.html"):
            page = self.page(url)
            self.assertIn("Dark Matter in Boxes", page)
            self.assertIn("<b>S. Mukherjee, A. Else</b> <span>An Institute</span>", page)
            self.assertNotIn("talks/originals", page)

    def test_both_pdf_readers_find_the_same(self):
        """PyMuPDF on a computer, PDFium in a browser."""
        from extra_utils import figures, pdfium
        pdf = pymupdf.open()
        cover = pdf.new_page()
        cover.insert_text((80, 80), "The Title", fontsize=30)
        cover.insert_text((80, 100), "Abstract")
        cover.insert_text((80, 120), "We study boxes.")
        page = pdf.new_page()
        page.draw_rect(pymupdf.Rect(80, 100, 280, 240), fill=(0, 0, 1))
        page.insert_text((80, 270), "Figure 1: A blue box.")
        page.insert_image(pymupdf.Rect(80, 400, 380, 600), stream=picture().getvalue())
        found = []
        for reader in (pymupdf, pdfium):
            with mock.patch.object(figures, "pymupdf", reader):
                pictures = list(figures.paper_figures(pdf.tobytes(), loose=True))
                found.append(([(number, caption) for number, caption, _ in pictures], figures.pdf_abstract(pdf.tobytes()),
                              figures.first_page(pdf.tobytes())[0], len(list(figures.slides(pdf.tobytes())))))
                self.assertAlmostEqual(pictures[0][2].width, 546, delta=8)
        self.assertEqual(*found)
        self.assertEqual(found[0], ([("1", "A blue box."), (None, "")], "We study boxes.", "The Title", 2))

    # --- merging and labels ---------------------------------------------------------------

    def test_every_list_can_merge(self):
        """In each list the second entry goes into the first, and nothing breaks."""
        from sections import SECTIONS
        for key, section in SECTIONS.items():
            with app.test_request_context(), self.subTest(key):
                row = next((row for row in section.rows() if section.partners(row)), None)
                if row is None:
                    continue
                other, count = section.partners(row)[0], len(section.rows())
                address = f"/admin/{key}/{row.id}/merge"
                numbers = row.id, other.id
            self.assertIn("Choose", self.admin.get(address).get_data(as_text=True))
            self.assertIn("This one stays", self.admin.get(f"{address}?with={numbers[1]}").get_data(as_text=True))
            answer = self.post(f"{address}?popup=1", **{"with": str(numbers[1])}).get_data(as_text=True)
            self.assertNotIn("alert-danger", answer, key)
            with app.app_context():
                left = [r.id for r in section.rows()]
                self.assertIn(numbers[0], left)
                self.assertNotIn(numbers[1], left)
                self.assertEqual(len(left), count - 1)
        for page in ("index.html", "publications.html", "teaching/works.html", "teaching/movies/index.html", "arts.html", "research.html"):
            self.page(f"/{page}")
        newest = self.admin.get("/admin/backups").get_data(as_text=True)
        self.assertIn('name="name"', newest)

    def test_what_merging_keeps(self):
        make = lambda **values: self.admin.post(f"{API}/publications", json={"authors": "S. Mukherjee", **values}).get_json()  # noqa: E731
        preprint = make(title="Halos, a preprint", year="2026", venue="arXiv:2601.1 [x]", abstract="One.", affiliations="S. Mukherjee | TIFR")
        journal = make(title="Halos", year="2027", venue="PRD 1", citations=7, abstract="Two.", affiliations="S. Mukherjee | TIFR\nB. | IIT")
        self.assertEqual(self.visitor.post(f"{API}/publications/{preprint['id']}/merge", json={"with": journal["id"]}).status_code, 401)
        one = self.admin.post(f"{API}/publications/{preprint['id']}/merge", json={"with": journal["id"]}).get_json()
        self.assertEqual((one["title"], one["venue"], one["citations"], one["abstract"], one["affiliations"]),
                         ("Halos, a preprint", "PRD 1", 7, "One.\n\nTwo.", "S. Mukherjee | TIFR\nB. | IIT"))
        self.assertEqual(self.visitor.get(f"{API}/publications/{journal['id']}").status_code, 404)
        self.assertEqual(self.admin.post(f"{API}/publications/{one['id']}/merge", json={"with": one["id"]}).status_code, 400)
        # A project hands over its papers and figures, and links to it lead to the other one.
        for name in ("First", "Second"):
            self.post("/admin/research/new", title=f"{name} Project", category="Thesis", summary=f"<p>{name} text.</p>")
        paper = make(title="Of the second", year="2027", project="second-project")
        self.admin.post(f"{API}/research/first-project/merge", json={"with": "second-project"})
        self.assertEqual(self.admin.get(f"{API}/publications/{paper['id']}").get_json()["project"], "first-project")
        page = self.page("/research/research_first_project.html")
        self.assertTrue("Second text." in page and "Of the second" in page)
        self.assertEqual(self.visitor.get("/research/research_second_project.html").status_code, 404)
        # Movies share a card and can be taken apart; headings are put together.
        cards = [row for row in self.api("gallery-items") if row["kind"] == "animation"]
        self.admin.post(f"{API}/gallery-items/{cards[0]['id']}/merge", json={"with": str(cards[1]["id"])})
        merged = self.api(f"gallery-items/{cards[0]['id']}")
        self.assertEqual(merged["more"][0]["src"], cards[1]["src"])
        self.post(f"/admin/gallery-items/{cards[0]['id']}/split")
        again = [row for row in self.api("gallery-items") if row["kind"] == "animation"]
        self.assertEqual([row["src"] for row in again], [row["src"] for row in cards])
        names = list(self.api("movie-headings").values())
        self.admin.put(f"{API}/movie-headings", json={"merge": [0, 1]})
        self.assertEqual(list(self.api("movie-headings").values()), [names[0], *names[2:]])

    def test_every_work_has_a_label(self):
        page = self.page("/teaching/works.html")
        self.assertEqual(page.count('<article class="work"'), page.count('class="work-label"'))
        label = lambda **values: self.admin.post(f"{API}/publications", json={"title": "Label", "authors": "x", "year": "2027", **values}).get_json()["id"]  # noqa: E731
        for expected, values in (("Preprint", {}), ("Preprint", {"venue": "arXiv:1"}), ("Paper", {"venue": "PRD"}), ("Poster", {"kind": "Poster"})):
            slug = label(**values)
            with app.app_context():
                self.assertEqual(Publication.query.filter_by(slug=slug).one().label, expected)
        self.assertEqual(self.admin.put(f"{API}/publications/{slug}", json={"kind": "Nonsense"}).status_code, 400)

    def test_python_code_is_readable_on_github_and_holds_nothing_private(self):
        from extra_utils.public_code import public_code
        code = public_code()
        for name in ("backend/app.py", "backend/routes/api.py", "backend/models/talk.py", "README.md"):
            self.assertIn(name, code)
        self.assertTrue(all(name == "README.md" or name.endswith((".py", ".txt")) for name in code))
        self.assertFalse([name for name in code if re.search("instance|data/|media/", name)])

    def test_tidy_abstract(self):
        self.assertEqual(arxiv.tidy(r"<p>A lu-\nminous \textit{test} at 5\,kpc, $a &lt; b$ and 10\% .</p>".replace("\\n", "\n")),
                         "A luminous test at 5 kpc, $a < b$ and 10% .")

    def test_images_stay_out_of_search(self):
        """Google may show the website and photos of the owner, and no other picture."""
        robots = self.page("/robots.txt")
        for line in ("Disallow: /*.jpg", "Disallow: /*.webp", "Disallow: /*.png", "Disallow: /*.mp4", "Disallow: /images/"):
            self.assertIn(line, robots)
        allowed = set(re.findall(r"^Allow: (/.+?)(?:\$|\?v=)$", robots, re.M))
        self.assertEqual(allowed, {"/images/TIFT_DTP_profile.webp", "/images/Profile.jpeg"})
        self.assertIn("User-agent: Googlebot-Image\nAllow: /images/", robots)
        for page in self.api("pages"):
            text = self.page(f"/{page['url']}")
            self.assertEqual("noimageindex" in text, page["url"] != "index.html", page["url"])
            self.assertEqual(re.findall(r'og:image" content="[^"]*?(/images/[^"?]+)', text), ["/images/Profile.jpeg"])
        self.assertIn("noindex", self.visitor.get("/images/tifr.png").headers["X-Robots-Tag"])
        self.assertNotIn("X-Robots-Tag", self.visitor.get("/images/Profile.jpeg").headers)
        pictures = set(re.findall(r"[^/>]+\.(?:jpe?g|png|webp|gif|svg)", self.page("/sitemap.xml")))
        self.assertLessEqual(pictures, {"TIFT_DTP_profile.webp", "Profile.jpeg"})

    def test_original_pictures_are_only_for_the_owner(self):
        original = next(p for p in sorted((MEDIA / "research/paper-figures-full").iterdir()) if p.suffix == ".png")
        address = f"/research/paper-figures-full/{original.name}"
        self.assertEqual([c.get(address).status_code for c in (self.visitor, self.admin)], [403, 200])
        for url in ("index.html", "research.html", "arts.html", "research/research_axion.html"):
            self.assertNotRegex(self.page(f"/{url}"), "paper-figures-full|gallery/full")
        style = self.page("/css/shared/figures.css")
        self.assertIn("body > * { display: none !important; }", style[style.index("@media print"):])  # nothing can be printed
        self.assertIn("paper-figures-full", self.admin.get("/research.html").get_data(as_text=True))
        for name in ("research", "artworks"):
            self.assertNotRegex(self.visitor.get(f"{API}/{name}").get_data(as_text=True), "paper-figures-full|gallery/full")

    def test_order_settings_headings_and_pictures_on_the_page(self):
        order = [row["id"] for row in self.api("research")]
        turned = [order[1], order[0], *order[2:]]
        self.assertIn(self.visitor.put(f"{API}/research/order", json={"ids": turned}).status_code, (401, 403))
        self.assertEqual(self.admin.put(f"{API}/research/order", json={"ids": turned}).status_code, 200)
        self.assertEqual([row["id"] for row in self.api("research")], turned)
        self.assertEqual(self.admin.put(f"{API}/settings", json={"private": False, "base_url": "https://evil.example"}).status_code, 400)
        old = self.admin.get(f"{API}/settings").get_json()["top_repos"]
        self.assertEqual(self.admin.put(f"{API}/settings", json={"top_repos": "https://github.com/me/one/\n\ntwo"}).status_code, 200)
        self.assertIn("data-top='[&#34;one&#34;, &#34;two&#34;]'".replace("'", '"'), self.page("/index.html"))
        self.admin.put(f"{API}/settings", json={"top_repos": old})
        page = self.page("/teaching/movies/index.html")
        self.assertGreaterEqual(page.count("loops/attractor-"), 76)
        self.assertEqual(self.visitor.post("/admin/picture", data={"file": (picture(), "x.png")}).status_code, 302)

    def test_nothing_foreign_runs_on_a_page(self):
        for page in self.api("pages"):
            text = self.page(f"/{page['url']}")
            self.assertIn("script-src &#39;self&#39;;", text, page["url"])
            self.assertNotRegex(text, r'<script[^>]+src="(https?:)?//', page["url"])
            self.assertNotRegex(text, r'<(iframe|form)[^>]+(src|action)="(https?:)?//', page["url"])
            self.assertNotRegex(text, r'\son(click|load|error)=|href="javascript:', page["url"])
        for link in ("javascript:alert(1)", "data:text/html,x"):
            self.assertEqual(self.admin.post(f"{API}/social-links", json={"label": "x", "icon": "github", "href": link}).status_code, 400, link)

    def test_publish_and_private_mode(self):
        remote, seed = WORK / "pages.git", WORK / "seed"
        run = lambda *args, cwd=WORK: subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)  # noqa: E731
        run("init", "-q", "--bare", "-b", "main", str(remote))
        run("clone", "-q", str(remote), str(seed))
        (seed / "old.html").write_text("old site")
        run("add", ".", cwd=seed)
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "old", cwd=seed)
        run("push", "-q", "origin", "HEAD:main", cwd=seed)

        self.assertIn("Published", self.post("/admin/publish").get_data(as_text=True))
        run("pull", "-q", "origin", "main", cwd=seed)
        self.assertFalse((seed / "old.html").exists())
        self.assertTrue((seed / "api/v1/publications.json").exists())
        self.assertTrue((seed / "research/paper-figures-web").exists())
        self.assertFalse((seed / "research/paper-figures-full").exists() or (seed / "images/gallery/full").exists())
        self.assertFalse((seed / "login").exists() or (seed / "admin").exists())
        self.assertIn("already up to date", self.post("/admin/publish").get_data(as_text=True))

        # Automatic publishing: saving alone puts the change online.
        publish.WAIT = 0.2
        self.post("/admin/publish", action="auto", auto_publish="1")
        self.post("/admin/news/new", title="Pushed by itself")
        for _ in range(60):
            time.sleep(0.25)
            run("pull", "-q", "origin", "main", cwd=seed)
            if "Pushed by itself" in (seed / "api/v1/news.json").read_text():
                break
        else:
            self.fail("the change was not pushed")
        time.sleep(0.5)
        self.assertIn("Everything is published", self.admin.get("/admin/publish").get_data(as_text=True))
        self.post("/admin/publish", action="auto")
        config_remote, publish.PAGES_REMOTE = publish.PAGES_REMOTE, "unused"
        subprocess.run(["git", "--git-dir", str(publish.CHECKOUT), "remote", "set-url", "origin", str(WORK / "gone.git")], check=True)
        self.assertIn("Not published", self.post("/admin/publish").get_data(as_text=True))
        self.assertIn("last publishing failed", self.admin.get("/admin/publish").get_data(as_text=True))
        subprocess.run(["git", "--git-dir", str(publish.CHECKOUT), "remote", "set-url", "origin", config_remote], check=True)

        self.post("/admin/visibility", private="1")
        self.post("/admin/publish")
        run("pull", "-q", "origin", "main", cwd=seed)
        self.assertFalse((seed / "api").exists() or (seed / "research/paper-figures-web").exists())
        for page in ("index.html", "research/research_axion.html"):
            text = (seed / page).read_text()
            self.assertIn("Access denied", text)
            self.assertNotIn("Mukherjee", text)
            self.assertIn('id="unlock"', text)
        # Nothing but the log in, the closed pages and encrypted files; nothing in them can be read.
        names = [p.relative_to(seed).as_posix() for p in seed.rglob("*") if p.is_file() and ".git/" not in p.as_posix()]
        self.assertTrue((seed / "backend/app.py").exists())
        readable = [n for n in names if not n.startswith(("vault/", "backend/")) and not n.endswith((".html", ".pdf"))]
        self.assertEqual(sorted(readable), [".nojekyll", "README.md", "js/vault/crypto.js", "js/vault/unlock.js", "robots.txt", "sitemap.xml", "sw.js"])
        self.assertFalse(any(b"Mukherjee" in (seed / n).read_bytes() for n in names if n.startswith("vault/")))
        self.edit_on_github_io(seed, run)
        # With the address of a server, every closed page on GitHub leads to the same page there.
        self.post("/admin/settings", login_url="https://example.org/login")
        self.post("/admin/publish")
        run("pull", "-q", "origin", "main", cwd=seed)
        text = (seed / "research/research_axion.html").read_text()
        for part in ("Access denied", 'href="https://example.org/login"', '"https://example.org/research/research_axion.html"'):
            self.assertIn(part, text)
        self.assertNotIn("location.replace", self.page("/index.html"))
        self.post("/admin/settings", login_url="")
        # The running site is closed to visitors as well, but not to the owner.
        self.assertIn("Access denied", self.page("/index.html"))
        for url in ("/images/tifr.png", "/api/v1/publications", "/js/main.js"):
            self.assertEqual(self.visitor.get(url).status_code, 403, url)
            self.assertEqual(self.admin.get(url).status_code, 200, url)
        self.assertEqual(self.visitor.get("/css/tools/panel.css").status_code, 200)
        page = self.admin.get("/index.html").get_data(as_text=True)
        self.assertTrue("timeline" in page and "Others: Access denied" in page)
        # The button opens it for others and comes back to the same page.
        opened = self.admin.post("/admin/visibility", data={"next": "/index.html"})
        self.assertEqual(opened.location, "/index.html")
        page = self.page("/index.html")
        self.assertTrue("timeline" in page and "owner-bar" not in page)
        self.assertEqual(self.visitor.post("/admin/visibility", data={"private": "1"}).location, "/login")
        self.assertEqual(self.admin.post("/admin/visibility", data={"next": "//evil.org"}).location, "/")
        self.post("/admin/settings", institute_name="TIFR", institute_href="https://www.tifr.res.in/")

    def edit_on_github_io(self, seed, run):
        """An edit in the browser on github.io comes back to this computer before anything is published from here."""
        lists = lambda: sealed.open_list((seed / "vault/index.bin").read_bytes())  # noqa: E731
        put = lambda index: (seed / "vault/index.bin").write_bytes(sealed.seal_list(index))  # noqa: E731
        push = lambda: (run("add", "-A", cwd=seed), run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "web", cwd=seed),  # noqa: E731
                        run("push", "-q", "origin", "HEAD:main", cwd=seed))

        def replace(index, path, data, **more):
            name = f"vault/{hashlib.md5(data).hexdigest()}.bin"
            (seed / name).write_bytes(sealed.seal(name, data))
            index["files"][path] = {**index["files"].get(path, {}), "b": name, "n": len(data), **more}

        def edited(title):
            index = lists()
            entry = index["files"]["vault/data.zip"]
            old = ZipFile(io.BytesIO(sealed.unseal(entry["b"], entry["n"], (seed / entry["b"]).read_bytes())))
            out = io.BytesIO()
            with ZipFile(out, "w") as new:
                for name in old.namelist():
                    data = old.read(name)
                    if name == "news.json":
                        data = json.dumps([{"title": title}, *json.loads(data)]).encode()
                    new.writestr(name, data)
            replace(index, "vault/data.zip", out.getvalue())
            replace(index, "images/from-the-web.png", b"a picture", t="image/png")
            put({**index, "v": index["v"] + 1, "token": "sealed key", "tokenSize": 10})
            push()

        edited("Written on github.io")
        self.post("/admin/publish")
        self.assertIn("Written on github.io", self.admin.get("/whatsnew.html").get_data(as_text=True))
        self.assertEqual((MEDIA / "images/from-the-web.png").read_bytes(), b"a picture")
        run("pull", "-q", "origin", "main", cwd=seed)
        self.assertEqual(lists()["token"], "sealed key")
        # Both sides changed: nothing is overwritten, and the version from here is kept.
        edited("Second one")
        self.post("/admin/news/new", title="Only here")
        self.assertIn("edited on github.io in the meantime", self.post("/admin/publish").get_data(as_text=True))
        page = self.admin.get("/whatsnew.html").get_data(as_text=True)
        self.assertTrue("Second one" in page and "Only here" not in page)
        newest = self.admin.get("/admin/backups").get_data(as_text=True).split('name="name" value="')[1].split('"')[0]
        self.assertIn("Only here", ZipFile(config.INSTANCE_DIR / f"backups/{newest}.zip").read("news.json").decode())
        (MEDIA / "images/from-the-web.png").unlink()

    def test_menus_and_pages_always_have_the_same_order(self):
        def menus(url):
            page = self.admin.get(url).get_data(as_text=True)
            bar = re.search(r'dropbtn active.*?<div class="dropdown-content">(.*?)</div>', page, re.S).group(1)
            side = re.search(r'<nav id="menu".*?</nav>', page, re.S).group(0).split("</a>", 1)[1]
            pick = re.compile(r'<a href="([^"]+)"[^>]*>([^<]+)</a>')
            return [link for link in pick.findall(bar) if link[1] != "Overview"], pick.findall(side)

        def same(url):
            bar, side = menus(url)
            self.assertTrue(bar)
            self.assertEqual(side[:len(bar)], bar, url)
            return [Path(href).name for href, _ in bar]

        for url in ("/research.html", "/teaching.html", "/comics.html"):
            same(url)
        projects = [p["id"] for p in self.admin.get(f"{API}/research").get_json()]
        self.assertEqual(self.admin.put(f"{API}/research/order", json={"ids": projects[::-1]}).status_code, 200)
        pages = [p["page"] for p in self.admin.get(f"{API}/research").get_json()]
        self.assertEqual(same("/research.html"), [page for page in pages if page in same("/research.html")])
        with app.app_context():  # and the other way round, from the menu
            entries = [str(child.id) for child in menu_of("research").children][::-1]
        self.assertEqual(self.admin.put(f"{API}/nav-items/order", json={"ids": entries}).status_code, 200)
        pages = [p["page"] for p in self.admin.get(f"{API}/research").get_json()]
        self.assertEqual(same("/research.html"), [page for page in pages if page in same("/research.html")])
        self.admin.put(f"{API}/research/order", json={"ids": projects})

    def test_doi_badges_and_one_date(self):
        for given, arxiv_id, wanted in (("", "2612.02490v2", [("10.48550/arXiv.2612.02490", "arxiv")]),
                                        ("https://doi.org/10.5281/zenodo.1", None, [("10.5281/zenodo.1", "zenodo")]),
                                        ("https://doi.org/10.48550/arXiv.2609.28652", "2609.28652", [("10.48550/arXiv.2609.28652", "arxiv")]),
                                        ("10.1000/abc", "2612.02490", [("10.1000/abc", "journal"), ("10.48550/arXiv.2612.02490", "arxiv")]),
                                        ("", None, [])):
            self.assertEqual(Publication(doi=given, arxiv=arxiv_id).dois, wanted)
        page = self.admin.get("/publications.html").get_data(as_text=True)
        self.assertEqual(len(set(re.findall(r"[Ll]ast updated:? [\w ]+", page))), 1)
        movies = self.admin.get("/teaching/movies/index.html").get_data(as_text=True)
        self.assertNotIn("Hoffmann", movies)  # captions name the movie only

    def test_merged_and_deleted_things_come_back_one_by_one(self):
        def state():
            return {name: data for name, data in undo.read_all().items() if name != "site.json"}

        def lists(name):
            return self.admin.get(f"{API}/{name}").get_json()

        start = state()
        one, two = lists("publications")[0], lists("publications")[3]
        self.assertEqual(self.admin.post(f"{API}/publications/{one['id']}/merge", json={"with": two["id"]}).status_code, 200)
        self.assertEqual(len(lists("publications")), len(start["publications.json"]) - 1)
        self.assertIn("owner-split", self.admin.get("/publications.html").get_data(as_text=True))
        plots = [f for f in lists("figures")][:3]  # then three plots at once, an edit, and a project
        self.post("/admin/figures/delete", ids=[p["id"] for p in plots], scope=plots[0]["topic_id"])
        self.assertEqual(self.admin.put(f"{API}/publications/{one['id']}", json={"year": "1999"}).status_code, 200)
        self.assertEqual(self.admin.put(f"{API}/publications/{lists('publications')[2]['id']}", json={"venue": "Kept"}).status_code, 200)
        project = lists("research")[-2]
        self.assertEqual(self.admin.delete(f"{API}/research/{project['id']}").status_code, 204)
        self.assertEqual(self.admin.get(f"/research/{project['page']}").status_code, 404)

        done = lists("undo")
        self.assertEqual([e["kind"] for e in done[:3]], ["delete", "delete", "merge"])
        self.assertIn("3 × figure", done[1]["name"])
        self.assertNotIn("change", done[0])
        for entry in (done[2], done[0], done[1]):  # not in the order in which they were made
            self.assertEqual(self.admin.post(f"{API}/undo/{entry['id']}").status_code, 200)
        self.assertEqual(self.admin.post(f"{API}/undo/{done[0]['id']}").status_code, 404)
        self.assertEqual(self.admin.get(f"/research/{project['page']}").status_code, 200)
        now = state()
        papers = {p["id"]: p for p in now["publications.json"]}
        self.assertEqual(papers[one["id"]].pop("year"), "1999")  # what was edited since stays
        self.assertEqual([p["id"] for p in now["publications.json"]], [p["id"] for p in start["publications.json"]])
        edited = next(p for p in now["publications.json"] if p.get("venue") == "Kept")
        for before in start["publications.json"]:
            if before["id"] == one["id"]:
                before.pop("year")
            if before["id"] == edited["id"]:
                before["venue"] = "Kept"
        for name in start:
            self.assertEqual(now[name], start[name], name)
        self.assertNotIn("owner-split", self.admin.get("/publications.html").get_data(as_text=True))

    def test_pages_are_light_and_nothing_is_missing(self):
        from extra_utils import bundles
        with app.app_context():
            pages = {page.url: (page.root, bundles.styles(page, False), bundles.scripts(page, False)) for page in Page.ordered()}
        known = bundles.current()["icons"]
        self.assertIn("building", known)  # only a style file names it, by its code
        for url, (root, styles, scripts) in pages.items():
            html, folder = self.page(f"/{url}"), (WORK / "media" / url).parent
            own = [link for link in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html) if "/all/" in f"/{link}"]
            self.assertEqual(len(own), 1, url)
            style = self.page("/" + own[0].removeprefix(root))
            for path in styles:  # every rule of every file is in there
                if path != bundles.ICONS:
                    self.assertIn(bundles.css(path), style, path)
            for name in re.findall(r"\bbi-([a-z0-9-]+)", html):
                self.assertTrue(name in known and f".bi-{name}::before" in style or bundles.ICONS in html, f"{url}: {name}")
            code = self.page("/" + re.search(r'<script type="module" src="([^"]+)"', html)[1].removeprefix(root))
            for name in scripts:
                self.assertIn(f"'{name}': ", code)
            for tag in re.findall(r"<img[^>]* srcset=[^>]*>", html):  # the picture itself is still there, beside its copies
                src = re.search(r' src="([^"]+)"', tag)[1]
                sizes = [part.split() for part in re.search(r' srcset="([^"]+)"', tag)[1].split(", ")]
                self.assertEqual(unquote(sizes[-1][0]), unquote(src), url)
                for address, width in sizes[:-1]:
                    with Image.open(folder / unquote(address)) as image:
                        self.assertEqual(f"{image.width}w", width, address)
                self.assertNotRegex(tag, "paper-figures-full|gallery/full|talks/originals")

    def test_an_icon_and_a_script_that_are_new(self):
        from extra_utils import bundles
        unused = next(name for name in bundles.all_icons() if name not in bundles.current()["icons"])
        self.assertIn(bundles.ICONS, bundles.finish(f'<head></head><body><i class="bi bi-{unused}">', ""))
        self.assertNotIn(bundles.ICONS, bundles.finish('<head></head><body><i class="bi bi-pencil">', ""))
        self.assertIn(bundles.FORMULAS, bundles.finish("<head></head><body>$x^2$", ""))
        before = re.search(r'all/plain.js\?v=\w+', self.page("/research/research_jets.html"))[0]
        file = WORK / "static/js/site/scroll-top.js"
        text = file.read_text()
        file.write_text(text + "\nexport const extra = 1;\n")
        try:
            page = self.page("/research/research_jets.html")
            self.assertNotIn(before, page)
            self.assertIn("extra", self.page("/all/plain.js"))
        finally:
            file.write_text(text)
        self.assertIn(before, self.page("/research/research_jets.html"))

    def test_a_database_from_before_the_undo_list_still_works(self):
        with app.app_context():
            Setting.query.filter_by(key="undo").delete()
            db.session.commit()
        for url in ("/index.html", "/publications.html", "/admin/undo", "/admin/backups"):
            self.assertEqual(self.admin.get(url).status_code, 200, url)
        self.assertEqual(self.admin.get(f"{API}/undo").get_json(), [])
        plots = self.api("figures")
        self.assertEqual(self.admin.delete(f"{API}/figures/{plots[0]['id']}").status_code, 204)
        entry = self.admin.get(f"{API}/undo").get_json()[0]
        self.assertEqual(self.admin.post(f"{API}/undo/{entry['id']}").status_code, 200)
        self.assertEqual(self.api("figures"), plots)

    def test_every_kind_of_merge_can_be_taken_apart(self):
        for section in SECTIONS.values():
            with app.app_context():
                pair = next(((row.id, others[0].id) for row in section.model.query.all() if (others := section.partners(row))), None)
            if not pair:
                continue
            before = undo.read_all()
            self.post(f"/admin/{section.key}/{pair[0]}/merge", **{"with": pair[1]})
            entry = json.loads((config.DATA_DIR / "undo.json").read_text())[0]
            self.assertNotEqual(undo.read_all(), before, section.key)
            self.post(f"/admin/undo/{entry['id']}")
            after = undo.read_all()
            for name in before:
                if name != "site.json":
                    self.assertEqual(after[name], before[name], f"{section.key}: {name}")
        self.assertNotEqual(self.visitor.get("/admin/undo").status_code, 200)
        self.assertEqual(self.visitor.get(f"{API}/undo").status_code, 401)


if __name__ == "__main__":
    unittest.main()
