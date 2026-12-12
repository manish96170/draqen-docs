import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "..", "index")
sys.path.insert(0, INDEX)
import build  # noqa: E402
import hygiene  # noqa: E402
import search as S  # noqa: E402

CSV_HEAD = "id,feature,slice,title,side,size,days,level,deps,soft_feature_deps,paths,acceptance,source\n"
CSV = CSV_HEAD + ("F00:U01,F00,,Clock and ids,api,S,0.5,1,,,internal/clock.go,\"works, really\",features/F00.md:10\n"
                  "F04:F04-U02,F04,,Issue create,api,M,1.0,2,F00:U01,,internal/issues.go,creates,features/F04.md:20\n")
STATUS = json.dumps({"schema": 1, "units": {"F00:U01": {"feature": "F00", "status": "built", "evidence": ["pr:#1"]},
                                            "F04:F04-U02": {"feature": "F04", "status": "not_confirmed", "evidence": []}},
                     "features": {"F00": {"built": 1, "in_progress": 0, "not_confirmed": 0, "status": "built",
                                          "undecidable": 0, "units": 1},
                                  "F04": {"built": 0, "in_progress": 0, "not_confirmed": 1, "status": "not_confirmed",
                                          "undecidable": 0, "units": 1}}})
DOC = """---
id: f04-issues
title: Issues core
audience: internal
status: designed
features: [F04]
entitlement: none
verified_against: 2026-12-11
owner: Docs team
---

# Issues core

Intro sentence one. Intro sentence two.

## Create

Creating an issue costs five units. See F00-U43 for the clock.

```
# not a heading
```

### Rules

Rule text with rich-text limits.
"""
CONTRACT = """# Owner feature: F04 (F04-01).
openapi: 3.1.0
x-draqen-stability: designed
paths:
  /issues:
    get:
      operationId: listIssues
      summary: "List issues"
      x-permissions: [issue.read]
      x-entitlement: null
      x-cost: { base: 1 }
      responses:
        "200": { description: ok }
    post:
      operationId: createIssue
      x-permissions: [issue.create]
      x-entitlement: issues_plus
      responses:
        "201": { description: ok }
components:
  schemas:
    Issue:
      type: object
      properties:
        id: { type: string }
    Other:
      type: string
"""


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def make_repo(root):
    write(root, "docs/features/F04-issues.md", DOC)
    write(root, "docs/research/idea.md", "# Idea\n\nA proposal about caching.\n")
    write(root, "docs/plain.md", "Just text, no heading.\n")
    write(root, "docs/tools/work-units/work-units.csv", CSV)
    write(root, "docs/tools/kb/status.json", STATUS)


def dump(path):
    return build.dump_hash(path)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.join(self.tmp, "repo")
        make_repo(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, name="x.sqlite", **kw):
        out = os.path.join(self.tmp, name)
        build.build(self.root, out, commit="c0ffee", log=io.StringIO(), **kw)
        return out


class ChunkingTests(unittest.TestCase):
    def test_sections_and_lines(self):
        _t, pieces = build.chunk_markdown(DOC, "x")
        paths = [p[0] for p in pieces]
        self.assertEqual(paths, ["Issues core", "Issues core > Create", "Issues core > Create > Rules"])
        create = pieces[1]
        self.assertIn("```", create[3])
        self.assertIn("# not a heading", create[3])
        self.assertEqual(DOC.split("\n")[create[4] - 1], "Creating an issue costs five units. See F00-U43 for the clock.")

    def test_cap_and_sentences(self):
        sent = "This is a sentence about things. "
        text = "# H\n\n" + sent * 200 + "\n"
        _t, pieces = build.chunk_markdown(text, "x", cap=300)
        self.assertGreater(len(pieces), 5)
        for p in pieces:
            self.assertLessEqual(len(p[3]), 300)
            self.assertTrue(p[3].rstrip().endswith("."))

    def test_long_word_is_split(self):
        _t, pieces = build.chunk_markdown("# H\n\n" + "x" * 1000, "x", cap=300)
        self.assertTrue(all(len(p[3]) <= 300 for p in pieces))

    def test_contract_rows(self):
        rows = build.contract_rows("contract/issues.yaml", CONTRACT)
        by = {r["doc_id"]: r for r in rows}
        self.assertEqual(set(by), {"listIssues", "createIssue", "schema:Issue", "schema:Other"})
        r = by["listIssues"]
        self.assertEqual((r["status"], r["feature_ids"], r["entitlement"]), ("designed", "F04", "none"))
        self.assertIn("GET /issues", r["body"])
        self.assertIn("x-permissions: [issue.read]", r["body"])
        self.assertEqual(by["createIssue"]["entitlement"], "issues_plus")
        self.assertNotIn("createIssue", by["listIssues"]["body"].replace("listIssues", ""))
        merged = build.contract_rows("contract/issues.yaml", CONTRACT.replace("x-draqen-stability: designed\n", ""))
        self.assertEqual({r["status"] for r in merged}, {"built"})
        unverified = build.contract_rows("contract/issues.yaml", CONTRACT.replace("x-draqen-stability: designed\n", ""), on_main=False)
        self.assertEqual({r["status"] for r in unverified}, {"contract"})


class StatusRuleTests(unittest.TestCase):
    SJ = json.loads(STATUS)

    def test_never_invents_built(self):
        self.assertEqual(build.doc_status("docs/research/a.md", {}), ("proposed", "proposed", "path"))
        self.assertEqual(build.doc_status("docs/spikes/a.md", {}), ("proposed", "proposed", "path"))
        self.assertEqual(build.doc_status("docs/features/a.md", {}), ("designed", "designed", "path"))
        self.assertEqual(build.doc_status("docs/other.md", {}), ("designed", "designed", "default"))
        self.assertEqual(build.doc_status("docs/features/a.md", {"status": "mixed"})[:2], ("mixed", "mixed"))

    def test_declared_built_needs_evidence(self):
        fm = {"status": "built"}
        self.assertEqual(build.doc_status("docs/features/a.md", fm, ["F04"], self.SJ)[:2], ("unconfirmed", "built"))
        self.assertEqual(build.doc_status("docs/features/a.md", fm, [], self.SJ)[:2], ("unconfirmed", "built"))
        self.assertEqual(build.doc_status("docs/features/a.md", fm, ["F00"], None)[:2], ("unconfirmed", "built"))
        self.assertEqual(build.doc_status("docs/features/a.md", fm, ["F00"], self.SJ)[:2], ("built", "built"))
        self.assertEqual(build.doc_status("docs/features/a.md", fm, ["F00", "F04"], self.SJ)[:2], ("unconfirmed", "built"))

    def test_declared_built_end_to_end(self):
        root = tempfile.mkdtemp()
        try:
            make_repo(root)
            for name, feats in (("claim", "[F04]"), ("proof", "[F00]")):
                write(root, "docs/features/%s.md" % name, DOC.replace("status: designed", "status: built").replace(
                    "id: f04-issues", "id: " + name).replace("features: [F04]", "features: " + feats))
            out = os.path.join(root, "o.sqlite")
            build.build(root, out, commit="c", log=io.StringIO())
            db = sqlite3.connect(out)
            q = "SELECT DISTINCT status, declared_status FROM chunks WHERE doc_id = ?"
            self.assertEqual(db.execute(q, ("claim",)).fetchall(), [("unconfirmed", "built")])
            self.assertEqual(db.execute(q, ("proof",)).fetchall(), [("built", "built")])
            hit = S.search(S.connect(out), "rich-text limits", feature="F04")[0]
            self.assertEqual((hit["status"], hit["declared_status"]), ("unconfirmed", "built"))
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_unit_rows_from_status_json(self):
        rows = {r["doc_id"]: r for r in build.unit_rows(CSV, STATUS)}
        self.assertEqual(rows["F00:U01"]["status"], "built")
        self.assertEqual(rows["F04:F04-U02"]["status"], "designed")
        self.assertIn("I cannot confirm this is built", rows["F04:F04-U02"]["body"])
        self.assertEqual(rows["status:F04"]["source_kind"], "status")
        self.assertEqual(rows["F00:U01"]["line_start"], 2)


def path_variants():
    u, h, v, t = "/Us" + "ers", "/ho" + "me", "/var/" + "folders", "/t" + "mp"
    return [u + "/someone/project/file.go", u + "/<name>/repo/x", "/private" + v + "/ls/abc/T/opencode/x",
            v + "/zz/yy/T/out", h + "/runner/work/x", h + "/<user>/.config/a", t + "/user-scratch/f.txt",
            "C:" + "\\" + "Us" + "ers" + "\\" + "bob" + "\\" + "x", "C:/Us" + "ers/bob/x", "`" + u + "/quoted/p`",
            "(" + u + "/paren/p)", "~" + "/.cache/tool/x", "~" + "/.config/dq/credentials.json", "~" + "/Library/Caches/pw",
            "~" + "/<name>/stuff", "~bob" + "/work/x", "$" + "HOME/.aws/cfg", "$" + "{HOME}/.ssh/id", "`~" + "/.local/share/x`"]


def secret_variants():
    return ["AK" + "IA" + "A" * 16, "gh" + "p_" + "a1" * 20, "xo" + "xb-" + "1234567890-abcdef",
            "pass" + "word" + ": " + "Zz9" * 8, "-----BEGIN " + "RSA PRIVATE" + " KEY-----"]


class HygieneTests(unittest.TestCase):
    def test_secrets(self):
        fake = {
            "aws-access-key": secret_variants()[0],
            "private-key-block": secret_variants()[4],
            "github-token": secret_variants()[1],
            "slack-token": secret_variants()[2],
            "jwt": ".".join(["ey" + "J" + "a" * 12, "ey" + "J" + "b" * 12, "c" * 12]),
            "credential-assignment": secret_variants()[3],
        }
        for name, text in fake.items():
            self.assertIn(name, hygiene.scan("see " + text + " here"), name)
        self.assertEqual(hygiene.scan("the password column is hashed; see docs/features/x.md and /v1/users/me"), [])

    def test_redact_paths(self):
        for p in path_variants():
            out, n = hygiene.redact_paths("see %s now" % p)
            self.assertGreaterEqual(n, 1, p)
            self.assertIn("<LOCAL_PATH>", out)
            self.assertFalse(hygiene.find_paths(out), (p, out))
        for ok in ("~~struck/out~~", "about ~/s each", "~5/day", "cost ~10/month", "x~/y", "a ~ b / c", "~/ alone", "/v1/me/home/data", "internal/home/**", "src/features/home/", "/v1/users/me", "see /tmp", "the tmp dir"):
            self.assertEqual(hygiene.redact_paths(ok), (ok, 0), ok)

    def test_end_to_end_no_path_or_secret_in_index(self):
        root = tempfile.mkdtemp()
        try:
            make_repo(root)
            body = "\n\n".join("## S%d\n\nline with %s here and F04 issue" % (i, p) for i, p in enumerate(path_variants()))
            write(root, "docs/paths.md", "# Paths\n\n" + body + "\n")
            write(root, "docs/title.md", "# Title with %s\n\ntext\n" % path_variants()[0])
            sec = secret_variants()
            write(root, "docs/secrets.md", "# Secrets\n\n" + "\n\n".join(
                "## K%d\n\nvalue %s here" % (i, x) for i, x in enumerate(sec)) + "\n\n## Fine\n\nplain text\n")
            write(root, "docs/tools/work-units/work-units.csv", CSV + "F04:F04-U09,F04,,Path unit,api,S,0.5,1,,,%s,ok,f.md:1\n" % path_variants()[0])
            out = os.path.join(root, "o.sqlite")
            meta = build.build(root, out, commit="c", log=io.StringIO())
            self.assertGreaterEqual(int(meta["path_redactions_total"]), len(path_variants()) + 2)
            self.assertEqual(meta["skipped_total"], str(len(sec)))
            db = sqlite3.connect(out)
            reasons = " ".join(r[0] for r in db.execute("SELECT reason FROM skipped"))
            self.assertIn("aws-access-key", reasons)
            texts = []
            for col in ("title", "section_path", "body", "keys", "doc_id"):
                texts += [r[0] for r in db.execute("SELECT %s FROM chunks" % col)]
            texts += [r[0] for r in db.execute("SELECT body FROM chunks_fts")]
            texts += [r[0] for r in db.execute("SELECT section_path FROM chunks_fts")]
            blob = "\n".join(texts)
            for p in path_variants() + sec:
                core = p.strip("`()")
                self.assertNotIn(core, blob, core)
            self.assertIn("<LOCAL_PATH>", blob)
            sdb = S.connect(out)
            res = []
            for q in ("paths", "someone", "project file", "LOCAL_PATH", "runner", "bob", "plain", "Title", "Path unit"):
                res += S.search(sdb, q, snippet=False, limit=100)
                res += S.search(sdb, q, limit=100)
            doc = S.get_doc(sdb, "docs/paths.md")
            res += doc["chunks"]
            res += [S.get_chunk(sdb, c["chunk_id"]) for c in doc["chunks"]]
            rb = repr(res)
            for p in path_variants() + sec:
                self.assertNotIn(p.strip("`()").replace("\\", "\\\\"), rb)
                self.assertNotIn(p.strip("`()"), rb)
            self.assertFalse(hygiene.find_paths(blob))
        finally:
            shutil.rmtree(root, ignore_errors=True)


FIXTURE_FRAGMENT = """openapi: 3.1.0
paths:
  "/dq/things":
    parameters: [ { $ref: '#/components/parameters/X' } ]
    get:
      operationId: listDq
    "post":
      operationId: createDq
  '/sq/things/{id}':
    parameters:
      - { name: id, in: path }
    patch:
      operationId: patchSq
    delete:
      operationId: deleteSq
  /plain/things: {}
  /plain/other:
    get:
      operationId: plainOther
      parameters:
        - name: q
          in: query
  /ref/item:
    $ref: 'other.yaml#/paths/~1x'
  /flow/item: { get: { operationId: flowOp } }
  /tail/slash/:
    put:
      operationId: putSlash  # trailing comment
components:
  schemas:
    Thing: { type: object }
"""


class ExtractionTests(unittest.TestCase):
    def test_path_key_forms(self):
        rows = build.contract_rows("contract/fix.yaml", FIXTURE_FRAGMENT)
        ops = {r["doc_id"]: r for r in rows if not r["doc_id"].startswith("schema:")}
        self.assertEqual(set(ops), {"listDq", "createDq", "patchSq", "deleteSq", "plainOther", "putSlash"})
        self.assertIn("POST /dq/things", ops["createDq"]["body"])
        self.assertIn("PATCH /sq/things/{id}", ops["patchSq"]["body"])
        self.assertIn("PUT /tail/slash/", ops["putSlash"]["body"])
        self.assertIn("schema:Thing", {r["doc_id"] for r in rows})

    def test_mismatch_warns_and_is_recorded(self):
        # the flow-style item is not extractable by the line scanner, so the builder must say so
        root = tempfile.mkdtemp()
        try:
            make_repo(root)
            api = os.path.join(root, "api")
            write(api, "contract/fix.yaml", FIXTURE_FRAGMENT)
            log = io.StringIO()
            meta = build.build(root, os.path.join(root, "o.sqlite"), api_root=api, commit="c", log=log)
            self.assertIn("WARNING: api:contract/fix.yaml has 7 operationId lines but 6 extracted", log.getvalue())
            self.assertEqual(json.loads(meta["contract_op_mismatches"]), ["contract/fix.yaml:operationId=7,extracted=6"])
            db = sqlite3.connect(os.path.join(root, "o.sqlite"))
            self.assertEqual(db.execute("SELECT op_lines, op_extracted FROM files WHERE source_file='api:contract/fix.yaml'").fetchone(), (7, 6))
            write(api, "contract/fix.yaml", FIXTURE_FRAGMENT.replace("  /flow/item: { get: { operationId: flowOp } }\n", ""))
            log = io.StringIO()
            meta = build.build(root, os.path.join(root, "o.sqlite"), api_root=api, commit="c", log=log)
            self.assertNotIn("WARNING", log.getvalue())
            self.assertEqual(meta["contract_op_mismatches"], "[]")
        finally:
            shutil.rmtree(root, ignore_errors=True)

    @unittest.skipUnless(os.environ.get("KB_API_ROOT"), "set KB_API_ROOT to a draqen-api checkout to run against real fragments")
    def test_real_fragments_every_operation_extracted(self):
        api = build.ApiSource(os.environ["KB_API_ROOT"], os.environ.get("KB_API_REF") or None)
        bad, total = [], 0
        for rel in api.list():
            if not rel.startswith("contract/"):
                continue
            text = api.read(rel)
            lines, got = build.contract_stats(rel, text, build.contract_rows(rel, text))
            total += got
            if lines != got:
                bad.append((rel, lines, got))
        self.assertEqual(bad, [])
        self.assertGreater(total, 0)


class BuildTests(Base):
    def test_meta_and_fields(self):
        out = self.build()
        db = sqlite3.connect(out)
        meta = dict(db.execute("SELECT key, value FROM meta"))
        self.assertEqual(meta["schema_version"], build.SCHEMA_VERSION)
        self.assertEqual(meta["docs_commit"], "c0ffee")
        self.assertEqual(meta["api_included"], "no")
        self.assertEqual(json.loads(meta["source_files"]), {"doc": 3, "unit": 1})
        row = db.execute("SELECT doc_id, status, audience, entitlement, repo, commit_sha, source_kind FROM chunks "
                         "WHERE section_path = 'Issues core > Create'").fetchone()
        self.assertEqual(row, ("f04-issues", "designed", "internal", "none", "draqen-docs", "c0ffee", "doc"))

    def test_index_exclude_list(self):
        write(self.root, "docs/tools/kb/DEMO.md", "# Demo\n\nZebracorn demo query.\n")
        write(self.root, "docs/tools/kb/eval/README.md", "# Eval\n\nZebracorn eval query.\n")
        write(self.root, "docs/tools/kb/README.md", "# KB overview\n\nOverview text.\n")
        self.assertTrue(build.excluded("docs/tools/kb/eval/questions.yaml") and build.excluded("docs/tools/kb/DEMO.md"))
        self.assertFalse(build.excluded("docs/tools/kb/README.md") or build.excluded("docs/tools/kb/mcp/README.md"))
        db = sqlite3.connect(self.build())
        files = {r[0] for r in db.execute("SELECT DISTINCT source_file FROM chunks")}
        self.assertIn("docs/tools/kb/README.md", files)
        self.assertNotIn("docs/tools/kb/DEMO.md", files)
        self.assertNotIn("docs/tools/kb/eval/README.md", files)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM chunks WHERE body LIKE '%Zebracorn%'").fetchone()[0], 0)

    def test_deterministic(self):
        a = self.build("a.sqlite")
        b = self.build("b.sqlite")
        self.assertEqual(dump(a), dump(b))

    def test_incremental_equals_full(self):
        out = self.build("inc.sqlite")
        write(self.root, "docs/research/idea.md", "# Idea\n\nA proposal about caching and more.\n")
        write(self.root, "docs/new.md", "# New\n\nnew doc\n")
        buf = os.path.join(self.tmp, "log.txt")
        with open(buf, "w") as log:
            build.build(self.root, out, prev_path=out, commit="c0ffee", log=log)
        with open(buf) as f:
            self.assertIn("reused=3 rebuilt=2", f.read())
        full = self.build("full.sqlite")
        self.assertEqual(dump(out), dump(full))

    def test_incremental_after_delete_and_config_change(self):
        out = self.build("inc.sqlite")
        os.remove(os.path.join(self.root, "docs/plain.md"))
        build.build(self.root, out, prev_path=out, commit="c0ffee", log=io.StringIO())
        self.assertEqual(dump(out), dump(self.build("full.sqlite")))

    def test_api_source_from_git_ref_and_tree(self):
        api = os.path.join(self.tmp, "api")
        write(api, "contract/issues.yaml", CONTRACT)
        write(api, "contract/common.yaml", "openapi: 3.1.0\n")
        write(api, "catalogs-snapshot/README.md", "# Catalogues\n\nsnapshot text\n")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@example.invalid")
        for cmd in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            subprocess.run(["git", "-C", api] + cmd, check=True, env=env, capture_output=True)
        out_ref = self.build("ref.sqlite", api_root=api, api_ref="main")
        out_tree = self.build("tree.sqlite", api_root=api)
        db = sqlite3.connect(out_ref)
        kinds = dict(db.execute("SELECT source_kind, count(*) FROM chunks GROUP BY 1"))
        self.assertEqual(kinds["contract"], 4)
        self.assertEqual(kinds["catalogue"], 1)
        self.assertEqual(dict(db.execute("SELECT key, value FROM meta"))["api_included"], "yes")
        self.assertEqual(db.execute("SELECT count(*) FROM chunks WHERE source_file LIKE '%common%'").fetchone()[0], 0)
        self.assertEqual({r[0] for r in sqlite3.connect(out_tree).execute("SELECT status FROM chunks WHERE source_kind='contract'")}, {"designed"})
        sha = subprocess.run(["git", "-C", api, "rev-parse", "main"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(db.execute("SELECT DISTINCT commit_sha FROM chunks WHERE source_kind='contract'").fetchall(), [(sha,)])
        write(api, "contract/issues.yaml", CONTRACT + "# edit\n")
        build.build(self.root, out_ref, api_root=api, api_ref="main", prev_path=out_ref, commit="c0ffee", log=io.StringIO())
        self.assertEqual(dump(out_ref), dump(self.build("ref2.sqlite", api_root=api, api_ref="main")))


class SearchTests(Base):
    def setUp(self):
        super().setUp()
        self.db = S.connect(self.build())

    def test_basic_and_filters(self):
        hits = S.search(self.db, "creating an issue cost")
        self.assertEqual(hits[0]["section_path"], "Issues core > Create")
        self.assertEqual(hits[0]["commit"], "c0ffee")
        self.assertIsInstance(hits[0]["score"], float)
        self.assertEqual(S.search(self.db, "proposal caching", status="designed"), [])
        self.assertEqual(S.search(self.db, "proposal caching", status="proposed")[0]["source_file"], "docs/research/idea.md")
        self.assertTrue(S.search(self.db, "issue", feature="F04", source_kind="doc"))
        self.assertEqual(S.search(self.db, "issue", feature="F99"), [])
        self.assertEqual(S.search(self.db, "issue", audience="customer"), [])
        self.assertEqual(len(S.search(self.db, "issue OR unit", limit=1)), 1)

    def test_ids_and_hyphens(self):
        self.assertEqual(S.search(self.db, "F00-U43")[0]["source_file"], "docs/features/F04-issues.md")
        self.assertEqual(S.search(self.db, "F04:F04-U02", source_kind="unit")[0]["doc_id"], "F04:F04-U02")

    def test_never_raises(self):
        for q in ["", "   ", None, 5, '"', "'", "AND", "OR NOT", "NEAR(", "a AND", "(((", "*", "title:foo", "foo*", "-x", "a-b-c",
                  "^ $ % ; --", "\\", "F00-U43 OR", "naïve café 日本語", "x" * 5000, "\x00", '"unterminated phrase', "col:"]:
            S.search(self.db, q)

    def test_unicode(self):
        write(self.root, "docs/uni.md", "# Café\n\nnaïve résumé text\n")
        db = S.connect(self.build("u.sqlite"))
        self.assertTrue(S.search(db, "naive resume"))

    def test_get_chunk_doc_related(self):
        c = S.search(self.db, "rich-text limits")[0]
        self.assertEqual(S.get_chunk(self.db, c["chunk_id"])["body"], c.get("body") or S.get_chunk(self.db, c["chunk_id"])["body"])
        self.assertIsNone(S.get_chunk(self.db, "nope"))
        doc = S.get_doc(self.db, "f04-issues")
        self.assertEqual(len(doc["chunks"]), 3)
        self.assertEqual(len(S.get_doc(self.db, "docs/features/F04-issues.md#Create")["chunks"]), 1)
        self.assertIsNone(S.get_doc(self.db, "missing"))
        rel = S.related(self.db, "f04")
        self.assertEqual(rel["feature"], "F04")
        self.assertIn("f04-issues", [d["doc_id"] for d in rel["docs"]])
        self.assertEqual(rel["depends_on"], ["F00"])

    def test_status_of(self):
        st = json.loads(STATUS)
        self.assertEqual(S.status_of("F00:U01", st)["status"], "built")
        self.assertEqual(S.status_of("F04-U02", st)["status"], "not_confirmed")
        self.assertIn("I cannot confirm", S.status_of("F04-U02", st)["answer"])
        self.assertEqual(S.status_of("F00-U01", st)["kind"], "unit")
        self.assertIn("I cannot confirm", S.status_of("F04", st)["answer"])
        self.assertNotIn("I cannot confirm", S.status_of("F00", st)["answer"])
        self.assertEqual(S.status_of("F99-U99", st)["status"], "unknown")
        self.assertEqual(S.status_of("", st)["status"], "unknown")

    def test_status_of_real_file(self):
        self.assertEqual(S.status_of("F00:U00")["status"], "built")


if __name__ == "__main__":
    unittest.main()
