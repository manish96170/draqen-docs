"""Truth phrases and output hygiene for the KB MCP server (docs/build/KB-TRUTH-RULES.md section 2)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index"))
import hygiene  # noqa: E402

CANNOT_CONFIRM = "I cannot confirm this is built."
NOT_BUILT = "designed/proposed, not built"
NOT_CONFIRMED_RULE = "not_confirmed means no evidence was found; it does not mean confirmed not built."
WITHHELD = "[withheld: secret-looking content]"
DESIGNED_LIKE = ("designed", "proposed", "mixed", "contract")


def _basis_state(basis):
    return basis.split(":", 1)[1] if (basis or "").startswith("status.json:") else ""


def truth_note(status, source_file="", basis="", declared=""):
    """The truth note for one result. Empty only when the effective status is built."""
    if status == "built":
        return ""
    state = _basis_state(basis)
    if status in DESIGNED_LIKE:
        note = "%s: %s." % (NOT_BUILT, source_file)
        if state == "in_progress":
            return note + " Work is in progress. " + CANNOT_CONFIRM
        if state == "undecidable":
            return note + " Status is undecidable: the evidence conflicts and no side is picked. " + CANNOT_CONFIRM
        if state in ("not_confirmed", "absent"):
            return note + " " + CANNOT_CONFIRM + " No evidence was found (not the same as confirmed not built)."
        return note
    known = "Declared %s in %s, but status.json has no built evidence for it." % (declared or "built", source_file)
    if status in ("unconfirmed",):
        return CANNOT_CONFIRM + " " + known
    return CANNOT_CONFIRM + " Status in the index: %s (%s)." % (status or "unknown", source_file)


def prefix_for(items):
    """Top-level text prefix for a set of results (each has status, source_file, truth). Empty when all are built."""
    lines = []
    designed = sorted({i["source_file"] for i in items if i.get("status") in DESIGNED_LIKE})
    if designed:
        lines.append("%s: %s." % (NOT_BUILT, ", ".join(designed[:5]) + (" and more" if len(designed) > 5 else "")))
    if any(i.get("status") not in DESIGNED_LIKE and i.get("status") != "built" for i in items) or any(
            CANNOT_CONFIRM in i.get("truth", "") for i in items):
        lines.append(CANNOT_CONFIRM)
    return "\n".join(lines)


def clean(obj):
    """Redact local paths and withhold secret-looking strings in every string of a JSON-like structure."""
    if isinstance(obj, str):
        if hygiene.scan(obj):
            return WITHHELD
        return hygiene.redact_paths(obj)[0]
    if isinstance(obj, list):
        return [clean(x) for x in obj]
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    return obj
