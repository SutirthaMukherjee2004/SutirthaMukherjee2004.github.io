"""What a page of this website may load and who may show it: only this website itself, and the few services named here.

GitHub Pages cannot send headers, so every page carries the policy in itself; a server and static/sw.js send it as
headers too, together with the one rule that works only there: no other website may put a page in a frame.
"""
from config import BROWSER, HOSTED

SERVICES = {
    "img-src": ["https://hits.sh"],                       # the visitor counter
    "connect-src": ["https://api.github.com",             # the list of repositories
                    "https://github-contributions-api.jogruber.de",
                    "https://abacus.jasoncameron.dev"],   # the love counter
}
RULES = {
    "default-src": ["'self'"],
    "script-src": ["'self'"],  # no script inside a text can run, wherever the text came from
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:", "blob:"],
    "media-src": ["'self'", "blob:"],
    "font-src": ["'self'", "data:"],
    "connect-src": ["'self'"],
    "frame-src": ["'self'"],
    "worker-src": ["'self'"],
    "form-action": ["'self'"],
    "base-uri": ["'none'"],
    "object-src": ["'none'"],
}


def policy(**more):
    """The rules as text; `more` adds sources, for example connect_src=["https://example.org"]."""
    extra = {name.replace("_", "-"): sources for name, sources in more.items()}
    return "; ".join(" ".join([name, *sources, *SERVICES.get(name, []), *extra.get(name, [])]) for name, sources in RULES.items())


def protect(response):
    if response.mimetype == "text/html" and (HOSTED or BROWSER):  # at home the preview of an editor is a frame too
        response.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    return response
