import csv
import io

from flask import Blueprint, Response, abort

from routes.auth import role_required
from sections import SECTIONS

export = Blueprint("export", __name__, url_prefix="/export")


def csv_response(rows, headers, filename):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=" + filename})


@export.route("/<key>")
@role_required("admin")
def export_section(key):
    section = SECTIONS.get(key) or abort(404)
    names = ([section.scope] if section.scope else []) + [f.name for f in section.fields]
    rows = [[section.value(row, name) for name in names] for row in section.rows()]
    return csv_response(rows, names, f"{key}.csv")
