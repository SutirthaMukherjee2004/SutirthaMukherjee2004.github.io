import re

from config import STATIC_DIR

_IMPORT = re.compile(r"""^\s*(?:import|export)\b[^'"]*?from\s*['"](\.[^'"]+)['"]|^\s*import\s*['"](\.[^'"]+)['"]""", re.M)


def module_graph(entries):
    """All JS modules reachable from the entries, for <link rel=modulepreload>."""
    js = STATIC_DIR / "js"
    seen, queue = [], [js / entry for entry in entries]
    while queue:
        path = queue.pop(0).resolve()
        if path in seen:
            continue
        seen.append(path)
        for match in _IMPORT.finditer(path.read_text(encoding="utf-8")):
            queue.append(path.parent / (match.group(1) or match.group(2)))
    return [path.relative_to(STATIC_DIR).as_posix() for path in seen]
