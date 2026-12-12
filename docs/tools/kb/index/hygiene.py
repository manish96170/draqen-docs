"""Output hygiene for the KB index: refuse text that looks like a secret or a local absolute path."""
import re

HYGIENE_VERSION = "1"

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

PATH_PATTERNS = [
    ("local-path", re.compile(r"(?<![\w.~-])/(?:Users|home)/[A-Za-z0-9._-]+/")),
    ("local-path", re.compile(r"(?<![\w.-])/(?:private/)?var/folders/")),
    ("local-path", re.compile(r"\b[A-Za-z]:\\+Users\\+")),
]


def scan(text):
    """Return a sorted list of distinct reason names; empty when the text is clean."""
    hits = set()
    for name, rx in SECRET_PATTERNS + PATH_PATTERNS:
        if rx.search(text):
            hits.add(name)
    return sorted(hits)
