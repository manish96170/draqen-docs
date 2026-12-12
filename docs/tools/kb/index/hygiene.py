"""Output hygiene for the KB index: drop chunks that look like secrets, redact local absolute paths."""
import re

HYGIENE_VERSION = "3"

SECRET_PATTERNS = [
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("private-key-block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("github-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("api-secret-key", re.compile(r"\bsk-[A-Za-z0-9_-]{24,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("credential-assignment", re.compile(
        r"(?i)\b(?:password|passwd|secret|api[_-]?key|token)\b\s*[:=]\s*[\"']?[A-Za-z0-9+/_\-]{20,}[\"']?(?=\s|$|[,;)])")),
]

_TAIL = r"[^\s\"'`)\]}>,;|]*"
PATH_PATTERNS = [
    ("local-path", re.compile(r"(?<![\w.~-])(?:/private)?/Users/(?:<[^>\s]*>|[^\s\"'`)\]},;|/]+)" + _TAIL)),
    ("local-path", re.compile(r"(?<![\w.~-])(?:/private)?/home/(?:<[^>\s]*>|[^\s\"'`)\]},;|/]+)/" + _TAIL)),
    ("local-path", re.compile(r"(?<![\w.~-])(?:/private)?/var/folders/" + _TAIL)),
    ("local-path", re.compile(r"(?<![\w.~-])/tmp/[^\s\"'`)\]},;|]+")),
    ("local-path", re.compile(r"\b[A-Za-z]:(?:\\+|/)Users(?:\\+|/)" + _TAIL)),
    # ~/x and ~user/x: a word boundary before ~, a path char after the slash, and not a one-letter unit such as ~/s
    ("local-path", re.compile(r"(?<![\w~.-])~(?:[A-Za-z][A-Za-z0-9._-]*)?/(?:<[^>\s]*>|[A-Za-z0-9._@-]{2,}|[A-Za-z0-9._@-](?=/))" + _TAIL)),
    ("local-path", re.compile(r"\$\{?HOME\}?/" + _TAIL)),
]
PLACEHOLDER = "<LOCAL_PATH>"


def scan(text):
    """Return a sorted list of distinct secret reason names; empty when the text has no secret-looking content."""
    return sorted({name for name, rx in SECRET_PATTERNS if rx.search(text)})


def find_paths(text):
    return any(rx.search(text) for _n, rx in PATH_PATTERNS)


def redact_paths(text):
    """Replace local absolute paths with <LOCAL_PATH>. Returns (text, number of replacements)."""
    total = 0
    for _name, rx in PATH_PATTERNS:
        text, n = rx.subn(PLACEHOLDER, text)
        total += n
    return text, total
