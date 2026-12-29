"""Packs the website for a web server: a few zip files and a setup script (see deploy/README.md).

    python -m extra_utils.bundle [folder]        default: instance/upload

Everything goes in, unchanged. Accounts, passwords and backups never leave this computer.
"""
import shutil
import sys
import zipfile
from pathlib import Path

from config import BASE_DIR, INSTANCE_DIR

# The code comes first, so that a new program version only needs the first zip file.
CONTENT = ["app.py", "config.py", "freeze.py", "requirements.txt", "data", "deploy", "extra_utils", "models", "routes",
           "sections", "static", "templates", "media"]
PART_BYTES = 90_000_000  # PythonAnywhere takes uploads up to 100 MB


def website_files():
    for name in CONTENT:
        path = BASE_DIR / name
        for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if file.is_file() and "__pycache__" not in file.parts:
                yield file


def bundle(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("website-*.zip"):
        old.unlink()
    parts, room, archive, total = 0, 0, None, 0
    for file in website_files():
        size = file.stat().st_size
        if archive is None or size > room:
            if archive:
                archive.close()
            parts, room = parts + 1, PART_BYTES
            archive = zipfile.ZipFile(folder / f"website-{parts}.zip", "w", zipfile.ZIP_DEFLATED)
        archive.write(file, file.relative_to(BASE_DIR))
        room, total = room - size, total + size
    archive.close()
    shutil.copy2(BASE_DIR / "deploy/setup.sh", folder)
    return parts, total


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else INSTANCE_DIR / "upload"
    count, size = bundle(target)
    print(f"{target}: {count} zip files and setup.sh, {size / 2 ** 20:.0f} MiB once unpacked")
