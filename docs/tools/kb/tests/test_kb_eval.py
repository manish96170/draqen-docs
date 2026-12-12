import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.join(HERE, "..")
ROOT = os.path.abspath(os.path.join(KB, "..", "..", ".."))
sys.path.insert(0, os.path.join(KB, "eval"))
import run_eval as R  # noqa: E402
import search as S  # noqa: E402
import test_kb_mcp as M  # noqa: E402

GOOD = """# comment
- id: A1
  question: How much does creating an issue cost?
  tool: kb_search
  expect: docs/features/F04-issues.md
- id: A2
  question: Which doc mentions the quokka?
  tool: kb_search
  expect: docs/features/F00-clock.md#Clock | docs/nothing.md
  status: built
- id: S1
  question: Is the clock unit built?
  tool: kb_status
  args: {"ref": "F00-U01"}
  status: built
- id: S2
  question: Is issue create built?
  tool: kb_status
  args: {"ref": "F04-U02"}
  status: not_confirmed
- id: N1
  question: Is F99-U01 built?
  tool: kb_status
  args: {"ref": "F99-U01"}
  negative: true
- id: N2
  question: Is there a hovercraft?
  tool: kb_search
  negative: true
  absent: hovercraft
"""


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = R.main(argv)
    return code, out.getvalue(), err.getvalue()


class ParserTests(unittest.TestCase):
    def test_good(self):
        qs = R.parse_questions(GOOD)
        self.assertEqual([q["id"] for q in qs], ["A1", "A2", "S1", "S2", "N1", "N2"])
        self.assertEqual(qs[0]["args"], {"query": "How much does creating an issue cost?"})
        self.assertEqual(qs[1]["expect"], ["docs/features/F00-clock.md#Clock", "docs/nothing.md"])
        self.assertTrue(qs[4]["negative"])
        self.assertEqual(qs[5]["absent"], ["hovercraft"])

    def bad(self, text, needle):
        with self.assertRaises(R.QuestionError) as c:
            R.parse_questions(text)
        self.assertIn(needle, str(c.exception))

    def test_malformed(self):
        self.bad("", "no questions")
        self.bad("- id: A\n  question: q\n  tool: kb_search\n", "needs expect")
        self.bad("- id: A\n  question: q\n  tool: kb_search\n  expect: x.md\n- id: A\n  question: q\n  tool: kb_search\n  expect: y.md\n",
                 "duplicate id")
        self.bad("- id: A\n  question: q\n  tool: nope\n  expect: x.md\n", "tool must be")
        self.bad("- id: A\n  question: q\n  tool: kb_status\n  status: built\n", "needs args")
        self.bad("- id: A\n  question: q\n  tool: kb_search\n  expect: x.md\n  colour: red\n", "unknown or malformed key")
        self.bad("- id: A\n  question: q\n  tool: kb_search\n  expect: x.md\n  status: shiny\n", "status must be")
        self.bad("- id: A\n  question: q\n  tool: kb_search\n  expect: x.md\n  negative: true\n", "no expected sources")
        self.bad("- id: A\n  question: why: because\n  tool: kb_search\n  expect: x.md\n", "must not contain")
        self.bad("- id: A\n  question: q\n  tool: kb_status\n  args: [1]\n  status: built\n", "args must be")
        self.bad("junk\n", "expected '- key: value'")
        self.bad("- id: A\n\tquestion: q\n", "tabs")
        self.bad("- id: A\n  question: q\n  tool: kb_search\n  expect: x.md\n  absent: z\n", "only for negative")


class EvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.db = M.make_index(cls.tmp)
        cls.qfile = os.path.join(cls.tmp, "q.yaml")
        with open(cls.qfile, "w", encoding="utf-8") as f:
            f.write(GOOD)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def evaluate(self, text=GOOD, **th):
        db = S.connect(self.db)
        try:
            return R.evaluate(db, R.parse_questions(text), th or None)
        finally:
            db.close()

    def test_metrics_and_pass(self):
        rep = self.evaluate()
        m = rep["metrics"]
        self.assertTrue(rep["passed"], rep)
        self.assertEqual((m["positive_search"], m["status_questions"], m["negatives"]), (2, 3, 2))
        self.assertEqual((m["hit@1"], m["hit@3"], m["hit@5"], m["mrr"]), (1.0, 1.0, 1.0, 1.0))
        self.assertEqual((m["status_correctness"], m["negative_correctness"]), (1.0, 1.0))
        self.assertEqual(rep["failing_questions"], [])

    def test_wrong_expected_source_fails(self):
        rep = self.evaluate(GOOD.replace("expect: docs/features/F04-issues.md", "expect: docs/features/F00-clock.md#Nothing"))
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["metrics"]["hit@3"], 0.5)
        self.assertEqual([r["id"] for r in rep["failing_questions"]], ["A1"])

    def test_wrong_status_fails(self):
        rep = self.evaluate(GOOD.replace("status: not_confirmed", "status: built"))
        self.assertFalse(rep["passed"])
        self.assertLess(rep["metrics"]["status_correctness"], 0.9)

    def test_negative_that_finds_support_fails(self):
        rep = self.evaluate(GOOD.replace("absent: hovercraft", "absent: quokka").replace("Is there a hovercraft?", "Is there a quokka?"))
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["metrics"]["negative_correctness"], 0.5)

    def test_unknown_unit_is_not_built(self):
        rep = self.evaluate()
        n1 = [r for r in rep["failing_questions"] if r["id"] == "N1"]
        self.assertEqual(n1, [])

    def test_api_questions_skipped_without_contract(self):
        rep = self.evaluate(GOOD + "- id: C1\n  question: Which operation creates an issue?\n  tool: kb_search\n  expect: contract/x.yaml\n  api: true\n")
        self.assertEqual(rep["metrics"]["skipped_api"], ["C1"])
        self.assertTrue(rep["passed"])

    def test_report_is_deterministic(self):
        a, b = self.evaluate(), self.evaluate()
        self.assertEqual(R.report_text(a), R.report_text(b))
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_mutation_broken_ranking_fails_threshold(self):
        """Dropping the best hit (a broken ranking) must turn the gate red; the intact ranking is green."""
        qs = GOOD.replace("expect: docs/features/F04-issues.md", "expect: docs/features/F04-issues.md#Create")
        self.assertTrue(self.evaluate(qs, hit3=1.0)["passed"])
        real = S.search

        def broken(db, query, **kw):
            return real(db, query, **dict(kw, limit=10))[::-1][:3] if query == "How much does creating an issue cost?" else real(db, query, **kw)
        with mock.patch.object(R.tools.S, "search", broken):
            rep = self.evaluate(qs, hit3=1.0)
        self.assertFalse(rep["passed"])
        self.assertIn("hit@3", rep["failures"][0])

    def test_mutation_no_results_fails(self):
        with mock.patch.object(R.tools.S, "search", lambda *a, **k: []):
            rep = self.evaluate()
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["metrics"]["hit@3"], 0.0)

    def test_cli_exit_codes_and_json(self):
        code, out, _ = run_main(["--db", self.db, "--questions", self.qfile])
        self.assertEqual(code, 0, out)
        self.assertIn("RESULT: PASS", out)
        code, out, _ = run_main(["--db", self.db, "--questions", self.qfile, "--json"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["passed"])
        code, out, _ = run_main(["--db", self.db, "--questions", self.qfile, "--min-hit3", "1.1"])
        self.assertEqual(code, 1)
        self.assertIn("RESULT: FAIL", out)

    def test_cli_bad_inputs_exit_2(self):
        bad = os.path.join(self.tmp, "bad.yaml")
        with open(bad, "w", encoding="utf-8") as f:
            f.write("- id: A\n  question: q\n")
        code, _, err = run_main(["--db", self.db, "--questions", bad])
        self.assertEqual(code, 2)
        self.assertIn("question file problem", err)
        code, _, err = run_main(["--db", os.path.join(self.tmp, "none.sqlite"), "--questions", self.qfile])
        self.assertEqual(code, 2)
        self.assertEqual(run_main(["--questions", os.path.join(self.tmp, "missing.yaml")])[0], 2)

    def test_cli_report_file(self):
        rf = os.path.join(self.tmp, "rep.json")
        run_main(["--db", self.db, "--questions", self.qfile, "--report-file", rf])
        with open(rf, encoding="utf-8") as f:
            self.assertTrue(json.load(f)["passed"])


BIG = "".join("## Part %d\n\nFiller text number %d about nothing.\n\n" % (i, i) for i in range(12))
NEG_DOCS = {
    "docs/features/F00-big.md": M.fm("f00-big", "built", "F00", "# Big\n\n" + BIG + "## Hovercraft\n\nThe hovercraft is mentioned here.\n"),
    "docs/features/F04-other.md": M.fm("f04-other", "designed", "F04", "# Other\n\nA plan for something else. Unrelated words only.\n"),
}


class StrictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        saved = dict(M.DOCS)
        M.DOCS.update(NEG_DOCS)
        try:
            cls.db = M.make_index(cls.tmp)
        finally:
            M.DOCS.clear()
            M.DOCS.update(saved)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def ev(self, text):
        db = S.connect(self.db)
        try:
            return R.evaluate(db, R.parse_questions(text))
        finally:
            db.close()

    def test_bare_file_of_big_doc_rejected(self):
        q = "- id: B1\n  question: What is in the big file?\n  tool: kb_search\n  expect: docs/features/F00-big.md\n"
        with self.assertRaises(R.QuestionError) as c:
            self.ev(q)
        self.assertIn("bare file", str(c.exception))
        code, _, err = run_main(["--db", self.db, "--questions", self._write(q)])
        self.assertEqual(code, 2)
        self.assertIn("bare file", err)

    def _write(self, text):
        p = os.path.join(self.tmp, "q.yaml")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def test_bare_file_allowed_with_file_wide_and_why_or_section(self):
        base = "- id: B1\n  question: hovercraft filler\n  tool: kb_search\n  expect: docs/features/F00-big.md%s\n"
        self.ev((base % "") + "  file_wide: true\n  why: whole document question\n")
        self.ev(base % "#Hovercraft")
        with self.assertRaises(R.QuestionError):
            R.parse_questions((base % "") + "  file_wide: true\n")

    def test_section_anchor_must_match_section(self):
        q = "- id: B1\n  question: hovercraft\n  tool: kb_search\n  expect: docs/features/F00-big.md#Part 3\n"
        self.assertFalse(self.ev(q)["passed"])

    def test_negative_with_built_unrelated_and_designed_result_fails(self):
        q = ("- id: N1\n  question: Is the hovercraft built?\n  tool: kb_search\n  negative: true\n")
        rep = self.ev(q + "- id: P\n  question: Is the hovercraft built?\n  tool: kb_search\n  expect: docs/features/F00-big.md#Hovercraft\n")
        self.assertFalse([r for r in rep["failing_questions"] if r["id"] == "P"])
        n = [r for r in rep["failing_questions"] if r["id"] == "N1"]
        self.assertTrue(n, "a built chunk that names the subject is a claim of existence")

    def test_negative_genuine_no_match_passes(self):
        q = "- id: N1\n  question: Is the zeppelin dock built?\n  tool: kb_search\n  negative: true\n"
        self.assertTrue(self.ev(q)["passed"] or self.ev(q)["metrics"]["negative_correctness"] == 1.0)

    def test_negative_designed_hit_without_verdict_fails(self):
        db = S.connect(self.db)
        real = R.tools.call

        def fake(d, name, args):
            t, st = real(d, name, args)
            d = {"source_file": "docs/features/F04-other.md", "section_path": "Other", "status": "designed", "title": "Other",
                 "snippet": "A plan for something else."}
            return "designed/proposed, not built: x.", dict(st, results=[d], no_match_terms=[])
        q = R.parse_questions("- id: N1\n  question: Is the zeppelin dock built?\n  tool: kb_search\n  negative: true\n")[0]
        with mock.patch.object(R.tools, "call", fake):
            self.assertFalse(R.run_question(db, q)["ok"])
        db.close()

    def test_negative_unrelated_built_result_fails(self):
        db = S.connect(self.db)
        q = R.parse_questions("- id: N1\n  question: Is the clock hovercraft built?\n  tool: kb_search\n  negative: true\n")[0]
        real = R.tools.call

        def fake(d, name, args):
            t, st = real(d, name, args)
            built = {"source_file": "docs/features/F00-clock.md", "section_path": "Clock", "status": "built", "title": "Clock",
                     "snippet": "The clock service is built."}
            return t, dict(st, results=[built] + st["results"])
        with mock.patch.object(R.tools, "call", fake):
            self.assertFalse(R.run_question(db, q)["ok"])
        db.close()

    def test_search_prefix_says_no_source_mentions(self):
        db = S.connect(self.db)
        text, st = R.tools.call(db, "kb_search", {"query": "zeppelin dock hovercraft"})
        self.assertIn("No source mentions zeppelin", text)
        self.assertIn("I cannot confirm this is built.", text)
        self.assertIn("zeppelin", st["no_match_terms"])
        text, st = R.tools.call(db, "kb_search", {"query": "hovercraft mentioned here"})
        self.assertEqual(st["no_match_terms"], [])
        self.assertNotIn("No source mentions", text)
        db.close()

    def test_same_section_results_are_collapsed(self):
        db = S.connect(self.db)
        hits = S.search(db, "filler text nothing", limit=5)
        keys = [(h["source_file"], h["section_path"]) for h in hits]
        self.assertEqual(len(keys), len(set(keys)))
        db.close()


PRIOR_DOCS = {
    "docs/features/F04-issues.md": M.fm("f04-issues", "designed", "F04", "# Issues\n\nThe lane owner approves the migration window.\n"),
    "docs/build/lanes/A/HANDOFF.md": "# Handoff\n\nThe lane owner approves the migration window. The lane owner approves the migration window.\n",
    "docs/features/F00-clock.md": M.fm("f00-clock", "built", "F00", "# Clock\n\nGlobal Mission control. Lane A handles the platform.\n\n# Other\n\nA lane for cars; A road.\n"),
}


class RetrievalPrincipleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        saved = dict(M.DOCS)
        M.DOCS.update(PRIOR_DOCS)
        try:
            cls.db = S.connect(M.make_index(cls.tmp))
        finally:
            M.DOCS.clear()
            M.DOCS.update(saved)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_log_docs_rank_after_reference_docs_but_stay_findable(self):
        hits = S.search(self.db, "lane owner approves migration window", limit=5)
        files = [h["source_file"] for h in hits]
        self.assertEqual(files[0], "docs/features/F04-issues.md")
        self.assertIn("docs/build/lanes/A/HANDOFF.md", files)

    def test_prior_off_lets_the_repetitive_log_win(self):
        with mock.patch.object(S, "PRIOR_W", 0.0):
            hits = S.search(self.db, "lane owner approves migration window", limit=5)
        self.assertEqual(hits[0]["source_file"], "docs/build/lanes/A/HANDOFF.md")

    def test_doc_prior_values(self):
        self.assertEqual(S.doc_prior("docs/adr/016-x.md"), 1.0)
        self.assertEqual(S.doc_prior("docs/build/lanes/B/TODO.md"), 0.0)
        self.assertEqual(S.doc_prior("docs/review/x.md"), 0.0)

    def test_phrase_terms_are_added_and_single_letter_ids_kept(self):
        q = S.sanitize("Who owns lane A")
        self.assertIn('"lane A"', q)
        with mock.patch.object(S, "PHRASE_ON", False):
            self.assertNotIn('"lane A"', S.sanitize("Who owns lane A"))

    def test_phrase_match_beats_scattered_words(self):
        hits = S.search(self.db, "Who owns lane A", limit=3)
        self.assertEqual(hits[0]["source_file"], "docs/features/F00-clock.md")


class QuestionFileTests(unittest.TestCase):
    """The shipped question set itself."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(KB, "eval", "questions.yaml"), encoding="utf-8") as f:
            cls.qs = R.parse_questions(f.read())

    def test_size_and_coverage(self):
        self.assertGreaterEqual(len(self.qs), 45)
        self.assertGreaterEqual(sum(1 for q in self.qs if q["negative"]), 6)
        self.assertGreaterEqual(sum(1 for q in self.qs if q["tool"] == "kb_status" and not q["negative"]), 8)

    def test_expected_files_exist(self):
        for q in self.qs:
            for p in q["expect"]:
                f = p.split("#")[0]
                if f.startswith("contract/") or f.startswith("catalogs-snapshot/") or "*" in f:
                    continue
                self.assertTrue(os.path.exists(os.path.join(ROOT, f)), "%s: %s" % (q["id"], f))

    def test_no_local_paths_or_dashes(self):
        with open(os.path.join(KB, "eval", "questions.yaml"), encoding="utf-8") as f:
            t = f.read()
        self.assertNotIn("\u2014", t)
        self.assertNotIn("/Users/", t)


class RankingChangeTests(unittest.TestCase):
    def test_stopwords_dropped_only_when_content_remains(self):
        self.assertEqual(S.sanitize("What is the flaky test policy"),
                         '"flaky" OR "test" OR "policy" OR "the flaky" OR "flaky test" OR "test policy"')
        self.assertEqual(S.sanitize("what is the"), '"what" OR "is" OR "the"')

    def test_contract_hint_words_dropped_and_detected(self):
        self.assertEqual(S.sanitize("which operation creates a webhook"), '"creates" OR "webhook"')
        self.assertTrue(S.contract_intent("which endpoint lists cycles"))
        self.assertFalse(S.contract_intent("flaky test policy"))

    def test_identifier_split(self):
        import build
        self.assertEqual(build.split_ident("createIssue"), "create Issue")
        self.assertEqual(build.split_ident("F00-U43"), "F00-U43")
        self.assertEqual(build.split_ident(""), "")


if __name__ == "__main__":
    unittest.main()
