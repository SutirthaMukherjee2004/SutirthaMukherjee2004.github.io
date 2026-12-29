"""The key of the encrypted website and of its private page.

GitHub Pages hands every file to everybody, so hiding a link would protect nothing: what others may not see is
encrypted (AES-256-GCM) before it leaves this computer, see extra_utils/sealed.py. The key is random and is itself
encrypted with a key derived from the owner's password (PBKDF2). The browser asks for the password and does the same
steps backwards (static/js/vault/). Neither the password nor the key is published.
"""
import base64
import hashlib
import json
import secrets
import threading

from config import INSTANCE_DIR

KEY_FILE = INSTANCE_DIR / "vault.json"
ITERATIONS = 1_000_000  # makes guessing passwords slow


def aes(key):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # the browser's copy of the app has its own
    return AESGCM(key)


def _derive(password, salt, iterations):
    return aes(hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations, 32))


def _read():
    if not KEY_FILE.exists():
        return None
    return {k: v if k == "iterations" else base64.b64decode(v) for k, v in json.loads(KEY_FILE.read_text()).items()}


def _write(values):
    draft = KEY_FILE.with_suffix(".tmp")
    draft.unlink(missing_ok=True)
    draft.touch(mode=0o600)
    draft.write_text(json.dumps(values))
    draft.replace(KEY_FILE)


def _opens(vault, password):
    from cryptography.exceptions import InvalidTag
    try:
        _derive(password, vault["salt"], vault["iterations"]).decrypt(vault["wrapped"][:12], vault["wrapped"][12:], None)
        return True
    except InvalidTag:
        return False


_one = threading.Lock()


def remember(password, changed=False):
    """Called where the owner's password is typed in. Returns True when the website has to be published again.

    A changed password locks the same key again. A new key would mean to encrypt and send the whole website anew;
    so somebody who knew the old password and kept the old files could still open them. To shut such a person out,
    delete instance/vault.json, log in here and publish.
    """
    with _one:  # two first log ins at once must not make two keys
        old = _read()
        if old and (not changed or _opens(old, password)):
            return False
        key = old["key"] if old else secrets.token_bytes(32)
        salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
        wrapped = nonce + _derive(password, salt, ITERATIONS).encrypt(nonce, key, None)
        text = {k: base64.b64encode(v).decode() for k, v in (("key", key), ("salt", salt), ("wrapped", wrapped))}
        _write({**text, "iterations": ITERATIONS})
        return True


def take_lock(lock):
    """The password was changed on github.io."""
    _write({"key": base64.b64encode(key()).decode(), **{k: lock[k] for k in ("salt", "wrapped", "iterations")}})


def key():
    return _read()["key"]


def box():
    return aes(key())


def mark():
    """Tells whether files were encrypted with the present key."""
    return hashlib.sha256(b"mark" + key()).hexdigest()[:8]


def ready():
    return KEY_FILE.exists()


def lock():
    """What the page tells the browser: useless without the password."""
    vault = _read()
    return {"salt": base64.b64encode(vault["salt"]).decode(), "iterations": vault["iterations"],
            "wrapped": base64.b64encode(vault["wrapped"]).decode()}
