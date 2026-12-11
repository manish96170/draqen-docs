#!/usr/bin/env python3
"""Validate KB front matter of docs (KB-0). Standard library only.

Default: validate every doc that HAS front matter, and require front matter for
docs under the directories listed in enforced-dirs.txt.
--check: additionally list in-scope docs that lack front matter (report only).
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SCHEMA_PATH = os.path.join(HERE, "schema", "frontmatter.schema.json")
ENFORCED_PATH = os.path.join(HERE, "enforced-dirs.txt")

SCOPE_DIRS = ["docs/features", "docs/data-model", "docs/adr", "docs/ui", "docs/build"]
EXEMPT_PREFIXES = ["docs/build/lanes/", "docs/build/claims/", "docs/tools/"]
EXEMPT_NAME = re.compile(r"handoff", re.I)
KNOWN_FEATURES = ["F%02d" % i for i in range(35)]


def load_schema():
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


def is_exempt(rel):
    if any(rel.startswith(p) for p in EXEMPT_PREFIXES):
        return True
    return bool(EXEMPT_NAME.search(os.path.basename(rel)))


def in_scope(rel):
    return any(rel.startswith(d + "/") for d in SCOPE_DIRS) and not is_exempt(rel)


def split_front_matter(text):
    """Return (block or None, error or None)."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "---":
        return None, None
    for i in range(1, len(lines)):
        if lines[i].rstrip() == "---":
            return "\n".join(lines[1:i]), None
    return None, "front matter opened with --- but never closed"


def _scalar(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    return s


def parse_block(block):
    """Parse the small YAML subset used by the schema: scalars, inline and block lists."""
    data = {}
    errors = []
    key = None
    for raw in block.split("\n"):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", raw)
        if m and not raw.startswith(" "):
            key, val = m.group(1), m.group(2).strip()
            if key in data:
                errors.append("duplicate key %s" % key)
            if val == "":
                data[key] = []  # block list follows (or empty value)
                data["\0empty:" + key] = True
            elif val.startswith("["):
                if not val.endswith("]"):
                    errors.append("unterminated list for %s" % key)
                    data[key] = []
                else:
                    inner = val[1:-1].strip()
                    data[key] = [_scalar(x) for x in inner.split(",")] if inner else []
            else:
                data[key] = _scalar(val)
            continue
        m = re.match(r"^\s+-\s+(.*)$", raw)
        if m and key is not None and isinstance(data.get(key), list):
            data[key].append(_scalar(m.group(1)))
            data.pop("\0empty:" + key, None)
            continue
        errors.append("cannot parse line: %r" % raw.strip())
    # an empty scalar value (key with nothing after) is a string "" unless it became a list
    for k in [k for k in data if k.startswith("\0empty:")]:
        real = k[len("\0empty:"):]
        data[real] = ""
        del data[k]
    return data, errors


def validate_data(data, schema):
    errs = []
    props = schema["properties"]
    for req in schema["required"]:
        if req not in data:
            errs.append("missing field: %s" % req)
    for k in sorted(data):
        if k not in props:
            errs.append("unknown field: %s" % k)
    for k, spec in props.items():
        if k not in data:
            continue
        v = data[k]
        if spec.get("type") == "array":
            if not isinstance(v, list):
                errs.append("%s must be a list" % k)
                continue
            item = spec["items"]
            seen = set()
            for x in v:
                if not re.match(item["pattern"], x):
                    errs.append("%s: invalid item %r" % (k, x))
                elif k == "features" and x not in KNOWN_FEATURES:
                    errs.append("features: unknown feature id %r (known F00..F34)" % x)
                if x in seen:
                    errs.append("%s: duplicate item %r" % (k, x))
                seen.add(x)
            continue
        if not isinstance(v, str):
            errs.append("%s must be a scalar" % k)
            continue
        if "enum" in spec and v not in spec["enum"]:
            errs.append("%s: %r not in %s" % (k, v, "|".join(spec["enum"])))
        if spec.get("minLength") and len(v) < spec["minLength"]:
            errs.append("%s must not be empty" % k)
        if "pattern" in spec and not re.match(spec["pattern"], v):
            errs.append("%s: %r does not match %s" % (k, v, spec["pattern"]))
    return errs


def load_enforced(path=ENFORCED_PATH):
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    out.append(line.rstrip("/"))
    return out


def list_docs(root):
    out = []
    for base, dirs, files in os.walk(os.path.join(root, "docs")):
        dirs.sort()
        for n in sorted(files):
            if n.endswith(".md"):
                out.append(os.path.relpath(os.path.join(base, n), root).replace(os.sep, "/"))
    return sorted(out)


def run(root, list_missing=False, enforced=None, out=sys.stdout):
    schema = load_schema()
    enforced = load_enforced() if enforced is None else enforced
    problems = []
    missing = []
    ids = {}
    checked = 0
    for rel in list_docs(root):
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            text = f.read()
        block, err = split_front_matter(text)
        if err:
            if not is_exempt(rel):
                problems.append("%s: %s" % (rel, err))
            continue
        if block is None:
            if in_scope(rel):
                missing.append(rel)
                if any(rel.startswith(d + "/") for d in enforced):
                    problems.append("%s: front matter required (enforced directory)" % rel)
            continue
        if is_exempt(rel):
            continue
        checked += 1
        data, perrs = parse_block(block)
        for e in perrs + validate_data(data, schema):
            problems.append("%s: %s" % (rel, e))
        if isinstance(data.get("id"), str):
            if data["id"] in ids:
                problems.append("%s: duplicate id %r (also %s)" % (rel, data["id"], ids[data["id"]]))
            ids[data["id"]] = rel
    if list_missing:
        print("docs missing front matter: %d" % len(missing), file=out)
        for m in missing:
            print("  " + m, file=out)
    for p in problems:
        print("ERROR " + p, file=out)
    print("front matter: checked=%d missing_in_scope=%d problems=%d" % (checked, len(missing), len(problems)), file=out)
    return 1 if problems else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="also list in-scope docs without front matter")
    ap.add_argument("--root", default=ROOT)
    a = ap.parse_args(argv)
    return run(a.root, list_missing=a.check)


if __name__ == "__main__":
    sys.exit(main())
