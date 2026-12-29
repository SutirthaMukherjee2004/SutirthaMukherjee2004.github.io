"""The Python programs, readable in the GitHub repository of the website: the folder backend/ and a README.

Only programs: no texts of the website, no pictures, no database, no passwords. Those stay in data/, media/ and instance/,
which go to GitHub encrypted, or not at all.
"""
from config import BASE_DIR

FOLDER = "backend"
FILES = ["app.py", "config.py", "freeze.py", "requirements.txt"]
PACKAGES = ["models", "routes", "sections", "extra_utils", "tests"]

README = """# sutirthamukherjee2004.github.io

The website https://sutirthamukherjee2004.github.io and the program behind it.

## Backend

`backend/` is the Python program that makes and edits the website: Flask, Flask-RESTful, SQLAlchemy with SQLite, Jinja.

| | |
| --- | --- |
| `app.py` | creates the app and registers the blueprints |
| `models/` | the database tables |
| `routes/` | the public pages, the REST API (`/api/v1`), the log in and the owner's forms |
| `sections/` | what can be edited: one declaration gives the form, the list, the API and the CSV file |
| `extra_utils/` | figures out of PDFs, arXiv and INSPIRE, movies, encryption, publishing |
| `freeze.py` | writes the finished website |
| `tests/` | checks of everything above on a throwaway copy |

GitHub Pages runs no Python. So the finished pages lie in this repository, and when the owner logs in, this same program
runs inside the browser (Pyodide) and saves changes as commits.

## Encrypted files

`vault/` holds the content of the website, encrypted (AES-256-GCM). It opens with the owner's password only.
"""


def public_code():
    """{address in the repository: file or contents}"""
    files = [BASE_DIR / name for name in FILES] + [f for name in PACKAGES for f in sorted((BASE_DIR / name).rglob("*.py"))]
    return {**{f"{FOLDER}/{f.relative_to(BASE_DIR).as_posix()}": f for f in files if "__pycache__" not in f.parts},
            "README.md": README.encode()}
