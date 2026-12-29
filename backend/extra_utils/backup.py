"""A copy of data/ is kept before every change, so any edit or deletion can be undone."""
import re
import shutil
import zipfile
from datetime import datetime

from config import DATA_DIR, INSTANCE_DIR

BACKUP_DIR = INSTANCE_DIR / "backups"
KEEP = 100


def make_backup():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
    shutil.make_archive(str(BACKUP_DIR / name), "zip", DATA_DIR)
    for old in list_backups()[KEEP:]:
        (BACKUP_DIR / f"{old}.zip").unlink()


def list_backups():
    return sorted((p.stem for p in BACKUP_DIR.glob("*.zip")), reverse=True)


def restore_backup(name):
    """Put data/ back to a backup. Returns False when there is no such backup."""
    path = BACKUP_DIR / f"{name}.zip"
    if not re.fullmatch(r"[\d_-]+", name) or not path.exists():
        return False
    make_backup()
    shutil.rmtree(DATA_DIR)
    with zipfile.ZipFile(path) as archive:
        archive.extractall(DATA_DIR)
    return True
