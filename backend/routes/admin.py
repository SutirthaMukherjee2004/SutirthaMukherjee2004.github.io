from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from config import BROWSER, PAGES_REPOSITORY
from extra_utils.arxiv import ARXIV_ID, ArxivError, add_paper, complete, find_papers, inspire_records, refresh
from extra_utils import settings as site_settings
from extra_utils.backup import list_backups, restore_backup
from extra_utils.publish import PublishError, publish_site, publish_soon, publish_status
from extra_utils.media import MediaError, plain_image
from extra_utils.pull import pull
from extra_utils.stats import publication_stats
from extra_utils.sync import load_data, save
from models import ContentBlock, GalleryItem, Page, Publication, Setting, Topic, db
from sections import GROUPS, SECTIONS
from sections.base import ValidationError

from .auth import local_path, role_required

admin = Blueprint("admin", __name__, url_prefix="/admin")


def get_section(key):
    return SECTIONS.get(key) or abort(404)


@admin.route("/")
@role_required("admin")
def index():
    return redirect("/")  # everything is edited on the website itself


@admin.route("/saved")
@role_required("admin")
def saved():
    return render_template("admin/saved.html")


def finish(url):
    """Forms opened over the website close when they are done; the others go back to their list."""
    return redirect(url_for("admin.saved") if request.args.get("popup") else url)


# Every section shares these pages: publications, research, figures, experience, ...

@admin.route("/<key>")
@role_required("admin")
def items(key):
    section = get_section(key)
    scopes = section.scopes()
    scope = request.args.get("scope", (scopes[0][0] or "") if scopes else None)
    try:
        filters = section.scope_filter(scope)
    except ValidationError:
        abort(404)
    return render_template("admin/items.html", section=section, rows=section.rows(**filters), scopes=scopes,
                           scope=scope)


# Two routes, because one function handles both create and edit.
@admin.route("/<key>/new", methods=["GET", "POST"])
@admin.route("/<key>/<int:item_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def item_form(key, item_id=None):
    section = get_section(key)
    row = db.get_or_404(section.model, item_id) if item_id else None
    scope = getattr(row, section.scope) if row and section.scope else request.args.get("scope")

    if request.method == "POST":
        pdf = getattr(row, "pdf", None)
        try:
            values = section.clean(form_values(section))
            if row is None:
                row = section.create(values, scope)
            else:
                section.apply(row, values)
            save(*section.urls(row))
        except ValidationError as error:
            db.session.rollback()
            flash(str(error), "danger")
            return render_template("admin/item_form.html", section=section, row=row, scope=scope, form=request.form,
                                   popup=request.args.get("popup"))
        flash(f"{section.singular} {'updated' if item_id else 'added'}", "success")
        added, problem = pull(section, row, pdf)
        if added:
            flash(f"Taken from the PDF: {', '.join(added)}", "success")
        if problem:
            flash(f"Saved, but without pictures: {problem}", "danger")
        if section.key == "research" and not item_id:
            flash("Now add its figures", "info")
            return redirect(url_for("admin.items", key="figures", scope=row.id))
        return finish(url_for("admin.items", key=key, scope=scope))

    return render_template("admin/item_form.html", section=section, row=row, scope=scope, popup=request.args.get("popup"))


@admin.route("/<key>/<int:item_id>/merge", methods=["GET", "POST"])
@role_required("admin")
def merge_item(key, item_id):
    """Choose an entry, read what will happen, merge."""
    section = get_section(key)
    row = db.get_or_404(section.model, item_id)
    others = section.partners(row)
    chosen = next((other for other in others if other.id == request.values.get("with", type=int)), None)
    if chosen and request.method == "POST":
        urls = {*section.urls(row), *section.urls(chosen)}
        try:
            section.merge(row, chosen)
            save(*urls)
            flash("Merged. More > Undo brings both back", "success")
            return finish(url_for("admin.items", key=key, scope=getattr(row, section.scope) if section.scope else None))
        except ValidationError as error:
            db.session.rollback()
            flash(str(error), "danger")
    lost = section.merged(row, chosen)[1] if chosen else []
    return render_template("admin/merge.html", name=section.name, note=section.merge_note, what=section.singular.lower(),
                           row=row, others=others, chosen=chosen, lost=lost, popup=request.args.get("popup"))


@admin.route("/<key>/<int:item_id>/split", methods=["POST"])
@role_required("admin")
def split_item(key, item_id):
    """Movies that were merged into one card get their own cards again."""
    section = get_section(key)
    row = db.get_or_404(section.model, item_id)
    if not hasattr(section, "split"):
        abort(404)
    section.split(row)
    save(*section.urls(row))
    flash("Every one has its own card again", "success")
    return finish(url_for("admin.items", key=key, scope=getattr(row, section.scope) if section.scope else None))


@admin.route("/movie-heading/<int:number>/merge", methods=["GET", "POST"])
@role_required("admin")
def merge_heading(number):
    """All movies of one heading go below another one."""
    names = [name for name, _ in GalleryItem.groups()]
    if number >= len(names):
        abort(404)
    chosen = request.values.get("with", type=int)
    if request.method == "POST" and chosen is not None and chosen < len(names) and chosen != number:
        GalleryItem.merge_groups(number, chosen)
        save("teaching/movies/index.html")
        flash("Merged. More > Undo brings both back", "success")
        return finish(url_for("admin.items", key="gallery-items", scope="animation"))
    rows = [{"id": i, "name": name} for i, name in enumerate(names)]
    return render_template("admin/merge.html", name=lambda row: row["name"], what="heading", row=rows[number], lost=[],
                           note="All its movies move below the first heading.", popup=request.args.get("popup"),
                           others=[row for row in rows if row["id"] != number],
                           chosen=rows[chosen] if chosen is not None and chosen < len(rows) and chosen != number else None)


def form_values(section):
    values = request.form.to_dict()
    for field in section.fields:
        upload = request.files.get(f"{field.name}_file")
        if field.kind == "file" and upload and upload.filename:
            values.update(field.take_upload(upload))
    return values


@admin.route("/<key>/<int:item_id>/delete", methods=["POST"])
@role_required("admin")
def delete_item(key, item_id):
    section = get_section(key)
    row = db.get_or_404(section.model, item_id)
    scope = getattr(row, section.scope) if section.scope else None
    urls = section.urls(row)
    section.delete(row)
    save(*urls)
    flash(f"{section.singular} removed", "success")
    return finish(url_for("admin.items", key=key, scope=scope))


@admin.route("/<key>/<int:item_id>/move/<direction>", methods=["POST"])
@role_required("admin")
def move_item(key, item_id, direction):
    section = get_section(key)
    row = db.get_or_404(section.model, item_id)
    section.move(row, {"up": -1, "down": 1}.get(direction, 0))
    save(*section.urls(row))
    scope = getattr(row, section.scope) if section.scope else None
    return finish(url_for("admin.items", key=key, scope=scope))


@admin.route("/project/<slug>")
@admin.route("/project/<slug>/<part>")
@role_required("admin")
def project(slug, part=None):
    """Shortcuts for a project's own page, which knows the project by its slug."""
    topic = Topic.query.filter_by(slug=slug).first_or_404()
    if part == "figures":
        return redirect(url_for("admin.items", key="figures", scope=topic.id))
    if part == "add-figure":
        return redirect(url_for("admin.item_form", key="figures", scope=topic.id, popup=1))
    return redirect(url_for("admin.item_form", key="research", item_id=topic.id, popup=1))


@admin.route("/arxiv", methods=["GET", "POST"])
@role_required("admin")
def arxiv():
    """Find the owner's papers on arXiv; add the chosen ones with their coauthors and figures."""
    papers = []
    try:
        if request.form.get("action") == "refresh":
            changed = refresh()
            records = inspire_records()
            for row in Publication.ordered():
                added = complete(row, records)
                if added:
                    save("index.html", "publications.html")  # one by one, so nothing is lost if a site stops answering
                    flash(f"{row.title}: {' and '.join(added)}", "success")
            save("index.html", "publications.html")
            flash(f"Citations updated for {changed} papers" if changed else "The citations are up to date", "success")
        elif request.method == "POST":
            chosen = request.form.getlist("paper") + ARXIV_ID.findall(request.form.get("number", ""))
            if not chosen:
                flash("Choose a paper, or paste an arXiv link", "danger")
            for number in sorted(set(chosen)):  # oldest first, so the newest ends on top
                row = add_paper(number)
                save("index.html", "publications.html")
                flash(f"Added: {row.title} ({len(row.figures)} figures)", "success")
        papers = find_papers()
    except ArxivError as error:
        db.session.rollback()
        flash(str(error), "danger")
    return render_template("admin/arxiv.html", papers=papers)


@admin.route("/publications/<int:item_id>/complete", methods=["POST"])
@role_required("admin")
def complete_paper(item_id):
    row = db.get_or_404(Publication, item_id)
    try:
        added = complete(row)
        if added:
            save("index.html", "publications.html")
        flash(f"Added: {' and '.join(added)}" if added else "Nothing new was found. Is there a PDF?",
              "success" if added else "info")
    except ArxivError as error:
        db.session.rollback()
        flash(str(error), "danger")
    return redirect(url_for("admin.item_form", key="publications", item_id=item_id, popup=request.args.get("popup")))


@admin.route("/visibility", methods=["POST"])
@role_required("admin")
def visibility():
    """"Access denied" for others, on or off; the live site is updated straight away."""
    db.session.get(Setting, "private").value = bool(request.form.get("private"))
    save()
    publish_soon(always=True)
    return redirect(local_path(request.form.get("next")) or "/")


@admin.route("/status")
@role_required("admin")
def status():
    return publish_status()


@admin.route("/text")
@role_required("admin")
def text():
    return render_template("admin/text.html", pages=Page.ordered())


@admin.route("/text/<int:page_id>", methods=["GET", "POST"])
@role_required("admin")
def text_form(page_id):
    page = db.get_or_404(Page, page_id)
    blocks = ContentBlock.ordered(page_key=page.content) if page.content else []
    if request.method == "POST":
        for block in blocks:
            block.html = request.form.get(block.block_key, block.html).replace("\r\n", "\n")
        page.description = request.form.get("description", "").strip()
        if page.footer is not None:
            page.footer = request.form.get("footer", "").strip()
        save(page.url)
        flash("Page updated", "success")
        return finish(url_for("admin.text"))
    return render_template("admin/text_form.html", page=page, blocks=blocks)


@admin.route("/settings", methods=["GET", "POST"])
@role_required("admin")
def settings():
    if request.method == "POST":
        values = {key: request.form[key] for key in site_settings.editable() if key in request.form}
        try:
            for key in ("photo", "banner"):
                upload = request.files.get(f"{key}_file")
                if upload and upload.filename:
                    values[key] = plain_image(upload)["path"]
            site_settings.change(values)
        except (MediaError, site_settings.SettingError) as error:
            db.session.rollback()
            flash(str(error), "danger")
            return render_template("admin/settings.html", values={**site_settings.editable(), **values})
        login_url = request.form.get("login_url", Setting.get("login_url")).strip()
        if not login_url or login_url.startswith("https://"):
            site_settings.put("login_url", login_url)
        save()
        flash("Settings saved", "success")
        return finish(url_for("admin.settings"))
    return render_template("admin/settings.html", values=site_settings.editable())


@admin.route("/picture", methods=["POST"])
@role_required("admin")
def picture():
    """A picture put into a text while editing on the page."""
    upload = request.files.get("picture")
    try:
        if not upload or not upload.filename:
            raise MediaError("choose a picture")
        return {"src": plain_image(upload, "images/uploads")["path"]}
    except MediaError as error:
        return {"message": str(error)}, 400


@admin.route("/statistics")
@role_required("admin")
def statistics():
    return render_template("admin/statistics.html", stats=publication_stats(Publication.ordered()))


@admin.route("/backups", methods=["GET", "POST"])
@role_required("admin")
def backups():
    if request.method == "POST":
        kept = {key: Setting.get(key) for key in ("private", "auto_publish")}
        if not restore_backup(request.form.get("name", "")):
            abort(404)
        load_data()
        for key, value in kept.items():  # an old backup must not make a hidden site public
            db.session.merge(Setting(key=key, value=value))
        save()
        flash("Restored. The state before this is in the list too.", "success")
        return redirect(url_for("admin.backups"))
    return render_template("admin/backups.html", backups=list_backups())


@admin.route("/publish", methods=["GET", "POST"])
@role_required("admin")
def publish():
    if request.form.get("action") == "auto":
        db.session.get(Setting, "auto_publish").value = bool(request.form.get("auto_publish"))
        save()
        flash("Automatic publishing is " + ("on" if Setting.get("auto_publish") else "off"), "success")
        return redirect(url_for("admin.publish"))
    if request.method == "POST":
        try:
            changed = publish_site()
            flash("Published. GitHub shows it in a minute or two." if changed else "The live site is already up to date.",
                  "success")
        except PublishError as error:
            flash(f"Not published: {error}", "danger")
        return redirect(url_for("admin.publish"))
    return render_template("admin/publish.html", base_url=Setting.get("base_url"), private=Setting.get("private"),
                           publish=publish_status(), browser=BROWSER, repository=PAGES_REPOSITORY)
