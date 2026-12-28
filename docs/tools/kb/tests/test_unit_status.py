import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import unit_status as u  # noqa: E402

DATA = {"units": {"F00:U01": {"feature": "F00", "status": "built", "flags": ["partial"], "partial_note": "p"},
                  "F00:U02": {"feature": "F00", "status": "in_progress", "claim": ["claimed"], "flags": ["blocked"], "blocked_by": "F00:U01"},
                  "F00:U03": {"feature": "F00", "status": "not_confirmed"}},
        "features": {"F00": {"units": 3, "built": 1, "in_progress": 1, "not_confirmed": 1, "undecidable": 0, "partial": 1, "blocked": 1}}}


class RenderTests(unittest.TestCase):
    def test_render(self):
        t = u.render(DATA)
        self.assertEqual(t, u.render(DATA))
        self.assertIn("| **all units** | **3** |", t)
        self.assertIn("blocked by: F00:U01", t)
        self.assertNotIn("U03", t)
        self.assertNotIn("\u2014", t)
