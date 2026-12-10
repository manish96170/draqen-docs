import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import validate_frontmatter as v  # noqa: E402

GOOD = """---
id: f04-issues-core
title: Issues core
audience: internal
status: mixed
features: [F04, F06]
entitlement: none
verified_against: 2026-12-11
owner: Lane B
---
body
"""


def check(block):
    data, perrs = v.parse_block(block)
    return perrs + v.validate_data(data, v.load_schema())


class ParseTests(unittest.TestCase):
    def test_good(self):
        block, err = v.split_front_matter(GOOD)
        self.assertIsNone(err)
        self.assertEqual(check(block), [])

    def test_block_list_and_quotes(self):
        block = GOOD.split("---")[1].replace("features: [F04, F06]", "features:\n  - F04\n  - 'F06'")
        self.assertEqual(check(block), [])

    def test_no_front_matter(self):
        self.assertEqual(v.split_front_matter("# Title\n"), (None, None))

    def test_unclosed(self):
        self.assertIsNotNone(v.split_front_matter("---\nid: x\n")[1])

    def test_bad_values(self):
        block = GOOD.split("---")[1]
        for old, new, frag in [
            ("status: mixed", "status: done", "status"),
            ("audience: internal", "audience: public", "audience"),
            ("features: [F04, F06]", "features: [F35]", "features"),
            ("features: [F04, F06]", "features: [F4]", "invalid item"),
            ("verified_against: 2026-12-11", "verified_against: yesterday", "verified_against"),
            ("entitlement: none", "entitlement: Pro Plan", "entitlement"),
            ("owner: Lane B", "owner:", "owner"),
            ("id: f04-issues-core", "id: Bad Id", "id"),
        ]:
            errs = check(block.replace(old, new))
            self.assertTrue(any(frag in e for e in errs), (old, new, errs))

    def test_missing_and_unknown(self):
        errs = check("id: x\nfoo: bar")
        self.assertTrue(any("missing field" in e for e in errs))
        self.assertTrue(any("unknown field: foo" in e for e in errs))

    def test_commit_sha(self):
        block = GOOD.split("---")[1].replace("2026-12-11", "5a6e8a8")
        self.assertEqual(check(block), [])


class RunTests(unittest.TestCase):
    def make(self, files):
        d = tempfile.mkdtemp()
        for rel, text in files.items():
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        return d

    def run_(self, files, **kw):
        d = self.make(files)
        out = io.StringIO()
        rc = v.run(d, out=out, **kw)
        return rc, out.getvalue()

    def test_missing_not_enforced(self):
        rc, out = self.run_({"docs/features/a.md": "# a\n"}, list_missing=True, enforced=[])
        self.assertEqual(rc, 0)
        self.assertIn("docs/features/a.md", out)

    def test_missing_enforced(self):
        rc, out = self.run_({"docs/features/a.md": "# a\n", "docs/adr/b.md": "# b\n"}, enforced=["docs/features"])
        self.assertEqual(rc, 1)
        self.assertIn("docs/features/a.md", out)
        self.assertNotIn("docs/adr/b.md: front", out)

    def test_exempt(self):
        rc, _ = self.run_({"docs/build/lanes/x.md": "# x\n", "docs/build/HANDOFF-x.md": "# h\n",
                           "docs/build/claims/F00-U00.md": "# c\n"}, enforced=["docs/build"])
        self.assertEqual(rc, 0)

    def test_invalid_present_fails_without_enforcement(self):
        rc, out = self.run_({"docs/ui/a.md": "---\nid: a\n---\n"}, enforced=[])
        self.assertEqual(rc, 1)
        self.assertIn("missing field", out)

    def test_duplicate_id(self):
        rc, out = self.run_({"docs/ui/a.md": GOOD, "docs/ui/b.md": GOOD}, enforced=[])
        self.assertEqual(rc, 1)
        self.assertIn("duplicate id", out)


if __name__ == "__main__":
    unittest.main()
