"""Tests for the docs finder against the real repo, so doc restructures that break lookups fail in CI."""
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import find  # noqa: E402


def call(*argv):
    out = io.StringIO()
    rc = find.run(["--json", "--all"] + list(argv), out)
    return rc, json.loads(out.getvalue())


def text(*argv):
    out = io.StringIO()
    rc = find.run(list(argv), out)
    return rc, out.getvalue()


def files(res, n=None):
    return [h["file"] + ":" + str(h["line"]) for h in res["hits"][:n]]


def has(res, rel, line=None, tol=0, n=None):
    for h in res["hits"][:n]:
        if h["file"] == rel and (line is None or abs(h["line"] - line) <= tol):
            return True
    return False


class Subcommands(unittest.TestCase):
    def test_unit_f10_92(self):
        rc, r = call("unit", "F10-92")
        self.assertEqual(rc, 0)
        s = "\n".join(r["summary"])
        self.assertIn("F10:U-F10-92", s)
        self.assertIn("F00:U06 F00:U58", s)
        self.assertIn("lane D", s)
        self.assertIn("db/migrations/planning/", s)
        self.assertIn("claim F10-92.md", s)
        self.assertTrue(has(r, "docs/features/F10-projects-roadmap.md", 1584, 60))

    def test_unit_both_forms(self):
        _, a = call("unit", "F00-U43")
        _, b = call("unit", "F00:U43")
        self.assertEqual(a["summary"], b["summary"])
        self.assertIn("F00:U43", a["summary"][0])

    def test_unit_unknown(self):
        rc, r = call("unit", "F99-U999")
        self.assertEqual(rc, 1)
        self.assertFalse(r["matched"])

    def test_claim_merged(self):
        _, r = call("claim", "F00-U43")
        s = "\n".join(r["summary"])
        self.assertIn("Status: merged", s)
        self.assertIn("F00-U43.md", s)

    def test_atom_sla_policy_manage(self):
        _, r = call("atom", "sla.policy.manage")
        s = "\n".join(r["summary"])
        self.assertIn("permission atom", s)
        self.assertIn("catalogue docs/catalogs/permissions.merged.yaml", s)
        self.assertTrue(any(h["file"] == "docs/features/F15-sla-calendars.md" for h in r["hits"]))
        self.assertTrue(any("draqen-api" in n for n in r["notes"]))

    def test_entitlement_key(self):
        _, r = call("atom", "docs.collab")
        self.assertIn("entitlement key", "\n".join(r["summary"]))

    def test_rule_r_f12_17(self):
        _, r = call("rule", "R-F12-17")
        self.assertTrue(has(r, "docs/features/F12-documents-collab-editing.md", 155, 5))

    def test_rule_with_suffix(self):
        _, r = call("rule", "LOCK-5d")
        self.assertTrue(has(r, "docs/features/F12-documents-collab-editing.md", 1556, 5))

    def test_rule_decision_ids(self):
        _, r = call("rule", "D-evt-9")
        self.assertTrue(has(r, "docs/catalogs/events.md"))
        _, r = call("rule", "B58-PERM1")
        self.assertTrue(has(r, "docs/features/DECISIONS-ANSWERED.md"))

    def test_decision(self):
        _, r = call("decision", "B57-Q2")
        self.assertTrue(has(r, "docs/features/DECISIONS-ANSWERED.md"))
        _, r = call("decision", "partition", "creator", "bootstrap")
        self.assertTrue(r["matched"])

    def test_table_kb_feedback(self):
        _, r = call("table", "kb_feedback")
        self.assertTrue(has(r, "docs/data-model/04-planning-views-content.md", 2869, 20))
        self.assertIn("F13", "\n".join(r["summary"]))

    def test_table_config_epochs(self):
        _, r = call("table", "config_epochs")
        self.assertTrue(has(r, "docs/data-model/03-workflow-fields-config.md", 1068, 20))

    def test_owner(self):
        _, r = call("owner", "docs/features/F15-sla-calendars.md")
        self.assertIn("lane E", "\n".join(r["summary"]))
        _, r = call("owner", "internal/platform/clock")
        self.assertIn("lane A", "\n".join(r["summary"]))

    def test_grep_scope(self):
        _, r = call("grep", "--scope", "data-model", "kb_feedback", "helpful")
        self.assertTrue(r["hits"])
        self.assertTrue(all(h["file"].startswith("docs/data-model/") for h in r["hits"]))


class Trial(unittest.TestCase):
    """The eight verified lookups of the earlier trial must land in the top results."""

    def top(self, words, rel, line=None, tol=60, n=8):
        _, r = call("where", *words.split())
        self.assertTrue(has(r, rel, line, tol, n), "%s not in top %d: %s" % (rel, n, files(r, n)))

    def test_idempotency_rule(self):
        self.top("idempotency rule", "docs/12-api-conventions.md", 61, 5, n=8)
        self.top("idempotency rule", "docs/features/F00-platform-kit.md", 616, 5, n=12)

    def test_rule_h(self):
        self.top("rule H", "docs/features/F00-platform-kit.md", 299, 5, n=3)
        self.top("rule H", "docs/features/F27-infra-deploy-observability.md", 1635, 5, n=3)

    def test_f10_92(self):
        self.top("F10-92", "docs/features/F10-projects-roadmap.md", 1584, 5, n=2)

    def test_boot_chunk_budget(self):
        self.top("boot chunk budget", "docs/features/F26-ui-shell-sync-engine.md", 950, 5, n=4)

    def test_bootstrap_chunk_size(self):
        self.top("bootstrap chunk size", "docs/features/F26-ui-shell-sync-engine.md", 697, 5, n=4)

    def test_f15_publish_atoms(self):
        self.top("F15 publish atoms", "docs/features/F15-sla-calendars.md", None, n=3)

    def test_docs_collab_ownership(self):
        self.top("docs.collab ownership", "docs/features/F12-documents-collab-editing.md", 155, 12, n=12)
        self.top("docs.collab ownership", "docs/features/F25-billing-plans-instance-admin.md", 147, 8, n=12)

    def test_f14_customers_fk(self):
        self.top("F14 customers FK", "docs/data-model/05-service-desk.md", 170, 3, n=10)


class Behaviour(unittest.TestCase):
    def test_where_single_token_routes(self):
        for q, via in (("F10-92", "unit"), ("sla.policy.manage", "atom"), ("R-F12-17", "rule"), ("kb_feedback", "table")):
            _, r = call("where", q)
            self.assertEqual(r.get("via"), via, q)

    def test_compact_by_default(self):
        _, out = text("where", "rule", "H")
        self.assertLessEqual(len(out.rstrip("\n").split("\n")), find.DEFAULT_LINES)

    def test_deterministic_and_rg_independent(self):
        _, a = call("where", "boot", "chunk", "budget")
        prev = os.environ.get("FIND_NO_RG")
        os.environ["FIND_NO_RG"] = "1"
        try:
            _, b = call("where", "boot", "chunk", "budget")
        finally:
            if prev is None:
                del os.environ["FIND_NO_RG"]
            else:
                os.environ["FIND_NO_RG"] = prev
        self.assertEqual(a, b)

    def test_no_absolute_paths_in_output(self):
        _, out = text("--all", "where", "idempotency", "rule")
        self.assertNotIn("/" + "Users/", out)
        self.assertNotIn(find.ROOT, out)


if __name__ == "__main__":
    unittest.main()
