# sutirthamukherjee2004.github.io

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
