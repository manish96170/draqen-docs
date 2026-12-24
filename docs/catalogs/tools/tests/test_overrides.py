import os
import sys
import unittest
from collections import namedtuple

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import merge  # noqa: E402

Src = namedtuple("Src", "name")
SRC = Src("00-merge-fixes-events.md")


def base():
    return {"member.joined": {"consumers_other": "RT billing (seat count)", "emitter": "identity"}}


class OverrideTests(unittest.TestCase):
    def test_valid_override_applies(self):
        m = base()
        applied, errs = merge.apply_overrides(m, [(SRC, 5, "member.joined", {"consumers_other": "CI RT billing (seat count)"})])
        self.assertEqual(errs, [])
        self.assertEqual(len(applied), 1)
        self.assertEqual(m["member.joined"]["consumers_other"], "CI RT billing (seat count)")

    def test_unknown_event_fails(self):
        _, errs = merge.apply_overrides(base(), [(SRC, 5, "nope.created", {"emitter": "identity"})])
        self.assertEqual(len(errs), 1)
        self.assertIn("unregistered", errs[0][2])

    def test_duplicate_override_fails_and_keeps_first(self):
        m = base()
        ov = [(SRC, 5, "member.joined", {"consumers_other": "CI billing"}), (SRC, 9, "member.joined", {"consumers_other": "AN billing"})]
        applied, errs = merge.apply_overrides(m, ov)
        self.assertEqual(len(errs), 1)
        self.assertIn("duplicate", errs[0][2])
        self.assertEqual(len(applied), 1)
        self.assertEqual(m["member.joined"]["consumers_other"], "CI billing")

    def test_different_fields_of_one_event_are_not_duplicates(self):
        _, errs = merge.apply_overrides(base(), [(SRC, 5, "member.joined", {"emitter": "identity"}), (SRC, 9, "member.joined", {"consumers_other": "CI billing"})])
        self.assertEqual(errs, [])

    def test_invalid_consumer_code_fails_and_is_not_applied(self):
        m = base()
        applied, errs = merge.apply_overrides(m, [(SRC, 5, "member.joined", {"consumers_other": "CX billing"})])
        self.assertEqual(applied, [])
        self.assertIn("unknown consumer code CX", errs[0][2])
        self.assertEqual(m["member.joined"]["consumers_other"], "RT billing (seat count)")

    def test_leading_valid_markers_pass(self):
        _, errs = merge.apply_overrides(base(), [(SRC, 5, "member.joined", {"consumers_other": "RT CI AU billing (seat count)"})])
        self.assertEqual(errs, [])

    def test_unknown_leading_marker_fails(self):
        _, errs = merge.apply_overrides(base(), [(SRC, 5, "member.joined", {"consumers_other": "CI ZZ billing"})])
        self.assertIn("unknown consumer code ZZ", errs[0][2])

    def test_all_caps_prose_after_lowercase_word_is_legal(self):
        _, errs = merge.apply_overrides(base(), [(SRC, 5, "member.joined", {"consumers_other": "CI billing API"})])
        self.assertEqual(errs, [])

    def test_all_caps_prose_directly_after_markers_is_a_marker(self):
        _, errs = merge.apply_overrides(base(), [(SRC, 5, "member.joined", {"consumers_other": "CI API billing"})])
        self.assertIn("unknown consumer code API", errs[0][2])


if __name__ == "__main__":
    unittest.main()
