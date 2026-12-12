import hashlib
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
KB = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(KB, "index"))
sys.path.insert(0, os.path.join(KB, "mcp"))
import build  # noqa: E402
import kb_truth  # noqa: E402
import search as S  # noqa: E402
import server as SRV  # noqa: E402
import tools  # noqa: E402

SERVER = os.path.join(KB, "mcp", "server.py")
CSV = ("id,feature,slice,title,side,size,days,level,deps,soft_feature_deps,paths,acceptance,source\n"
       "F00:U01,F00,,Clock and ids,api,S,0.5,1,,,internal/clock.go,works,features/F00.md:10\n"
       "F04:F04-U02,F04,,Issue create,api,M,1.0,2,F00:U01,,internal/issues.go,creates,features/F04.md:20\n"
       "F04:F04-U03,F04,,Issue edit,api,M,1.0,2,F00:U01,,internal/edit.go,edits,features/F04.md:30\n"
       "F04:F04-U04,F04,,Issue merge,api,M,1.0,2,F00:U01,,internal/merge.go,merges,features/F04.md:40\n")
UNITS = {"F00:U01": {"feature": "F00", "status": "built", "evidence": ["claim:merged", "pr:#7"]},
         "F04:F04-U02": {"feature": "F04", "status": "not_confirmed"},
         "F04:F04-U03": {"feature": "F04", "status": "in_progress", "claim": ["claimed"]},
         "F04:F04-U04": {"feature": "F04", "status": "undecidable", "reasons": ["merged PR title says revert/partial: #9"]}}
FEATURES = {"F00": {"built": 1, "in_progress": 0, "not_confirmed": 0, "status": "built", "undecidable": 0, "units": 1},
            "F04": {"built": 0, "in_progress": 1, "not_confirmed": 1, "status": "partly_built", "undecidable": 1, "units": 3}}
PRS = [{"number": 7, "title": "F00-U01: clock and ids"}, {"number": 9, "title": "revert F04-U04 merge"}]


def fm(i, status, feats, extra=""):
    return ("---\nid: %s\ntitle: %s\naudience: internal\nstatus: %s\nfeatures: [%s]\nentitlement: none\n"
            "verified_against: 2026-12-11\nowner: Docs team\n---\n\n" % (i, i.upper(), status, feats)) + extra


DOCS = {
    "docs/features/F04-issues.md": fm("f04-issues", "designed", "F04",
                                      "# Issues core\n\nIssues are created with a cost of five units.\n\n## Create\n\nCreating an issue "
                                      "costs five units. Zebrafish keyword.\n\n## Edit\n\nEditing an issue.\n"),
    "docs/features/F00-clock.md": fm("f00-clock", "built", "F00", "# Clock\n\nThe clock service is built. Quokka keyword.\n"),
    "docs/features/F04-claims-built.md": fm("f04-claims-built", "built", "F04",
                                            "# Claimed built\n\nThis doc declares built but has no evidence. Wombat keyword.\n"),
    "docs/research/idea.md": "# Idea\n\nA proposal about caching. Axolotl keyword.\n",
    "docs/features/F04-leak.md": fm("f04-leak", "designed", "F04",
                                    "# Leak\n\nSee the checkout at /Users/someone/work/draqen for Narwhal keyword.\n"),
    "docs/tools/work-units/work-units.csv": CSV,
    "docs/tools/kb/status.json": json.dumps({"schema": 1, "units": UNITS, "features": FEATURES}),
    "docs/tools/kb/merged-prs.json": json.dumps(PRS),
}


def make_index(tmp):
    root = os.path.join(tmp, "repo")
    for rel, text in DOCS.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    out = os.path.join(tmp, "kb.sqlite")
    build.build(root, out, commit="c0ffee0123456789", log=io.StringIO())
    return out


class Proc:
    def __init__(self, db, env=None):
        e = dict(os.environ, **(env or {}))
        self.p = subprocess.Popen([sys.executable, SERVER] + (["--db", db] if db else []), stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=e)
        self.n = 0

    def send(self, obj):
        self.p.stdin.write((obj if isinstance(obj, str) else json.dumps(obj)) + "\n")
        self.p.stdin.flush()

    def rpc(self, method, params=None):
        self.n += 1
        msg = {"jsonrpc": "2.0", "id": self.n, "method": method}
        if params is not None:
            msg["params"] = params
        self.send(msg)
        return self.read()

    def read(self):
        line = self.p.stdout.readline()
        return json.loads(line) if line else None

    def call(self, name, args):
        return self.rpc("tools/call", {"name": name, "arguments": args})["result"]

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)
        err = self.p.stderr.read()
        self.p.stdout.close()
        self.p.stderr.close()
        return err


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.db = make_index(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.s = Proc(self.db)
        self.s.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
        self.s.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def tearDown(self):
        self.s.close()

    def text(self, name, args):
        r = self.s.call(name, args)
        return r["content"][0]["text"], r["structuredContent"], r["isError"]


class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.db = make_index(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_initialize_negotiation(self):
        for want, got in (("2025-06-18", "2025-06-18"), ("2024-11-05", "2024-11-05"), ("1999-01-01", "2025-06-18"), (None, "2025-06-18")):
            s = Proc(self.db)
            p = {"capabilities": {}} if want is None else {"protocolVersion": want, "capabilities": {}}
            r = s.rpc("initialize", p)["result"]
            self.assertEqual(r["protocolVersion"], got)
            self.assertIn("tools", r["capabilities"])
            self.assertEqual(r["serverInfo"]["name"], "draqen-kb")
            s.close()

    def test_tools_list_ping_notification_and_errors(self):
        s = Proc(self.db)
        names = [t["name"] for t in s.rpc("tools/list")["result"]["tools"]]
        self.assertEqual(names, ["kb_search", "kb_get", "kb_status", "kb_related"])
        for t in s.rpc("tools/list")["result"]["tools"]:
            self.assertEqual(t["inputSchema"]["type"], "object")
            self.assertTrue(t["inputSchema"]["required"])
        self.assertEqual(s.rpc("ping")["result"], {})
        s.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        s.send({"jsonrpc": "2.0", "method": "notifications/whatever", "params": {"x": 1}})
        s.send({"jsonrpc": "2.0", "method": "tools/list"})  # no id: no response
        r = s.rpc("nope/method")
        self.assertEqual(r["error"]["code"], -32601)
        self.assertEqual(r["id"], s.n)  # the next line read is this reply, so no response came for the notifications
        s.send("{not json")
        self.assertEqual(s.read()["error"]["code"], -32700)
        s.send("[1,2]")
        self.assertEqual(s.read()["error"]["code"], -32600)
        s.send('{"jsonrpc":"1.0","id":5,"method":"ping"}')
        self.assertEqual(s.read()["error"]["code"], -32600)
        s.send('{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"nope"}}')
        self.assertEqual(s.read()["error"]["code"], -32602)
        s.send('{"jsonrpc":"2.0","id":null,"method":"ping"}')
        r = s.read()
        self.assertEqual((r["id"], r["result"]), (None, {}))
        s.send('{"jsonrpc":"2.0","id":null,"method":"tools/call","params":{"name":"kb_status","arguments":{"ref":"F00-U01"}}}')
        r = s.read()
        self.assertIsNone(r["id"])
        self.assertFalse(r["result"]["isError"])
        for bad in ("true", "false", "{}", "[1]", "1.5e0x"):
            s.send('{"jsonrpc":"2.0","id":%s,"method":"ping"}' % bad)
            r = s.read()
            self.assertEqual(r["error"]["code"], -32700 if bad == "1.5e0x" else -32600, bad)
        s.send('{"jsonrpc":"2.0","id":7,"method":"ping","params":[1]}')
        self.assertEqual(s.read()["error"]["code"], -32602)
        self.assertEqual(s.rpc("ping")["result"], {})  # still alive
        err = s.close()
        self.assertNotIn("Traceback", err)

    def test_stdout_only_protocol_and_large_input(self):
        s = Proc(self.db)
        s.send('{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"kb_search","arguments":{"query":"%s"}}}' % ("x" * 400000))
        r = s.read()
        self.assertTrue(r["result"]["isError"])
        self.assertIn("too long", r["result"]["content"][0]["text"])
        s.send("z" * 1500000)  # oversized line is rejected and discarded
        self.assertEqual(s.read()["error"]["code"], -32600)
        self.assertEqual(s.rpc("ping")["result"], {})
        s.close()

    def test_missing_db(self):
        for args in (None, os.path.join(self.tmp, "nope.sqlite")):
            s = Proc(args)
            self.assertEqual(s.p.wait(timeout=10), 2)
            err = s.p.stderr.read()
            self.assertIn("gh run download", err)
            self.assertIn("kb-index", err)
            self.assertEqual(s.p.stdout.read(), "")
            s.p.stdout.close()
            s.p.stderr.close()
            s.p.stdin.close()
        bad = os.path.join(self.tmp, "bad.sqlite")
        with open(bad, "wb") as f:
            f.write(b"not a database" * 100)
        s = Proc(bad)
        self.assertEqual(s.p.wait(timeout=10), 2)
        self.assertIn("gh run download", s.p.stderr.read())
        s.p.stdout.close()
        s.p.stderr.close()
        s.p.stdin.close()

    def test_env_var(self):
        s = Proc(None, env={"DRAQEN_KB_INDEX": self.db})
        self.assertEqual(s.rpc("ping")["result"], {})
        s.close()


PROV = ("source_file", "section_path", "line_start", "line_end", "status", "declared_status", "commit", "source_kind")


class ProvenanceTests(Base):
    def walk(self, st):
        """Result items: every dict with a source_file key."""
        if isinstance(st, dict):
            if "source_file" in st:
                yield st
            for v in st.values():
                yield from self.walk(v)
        elif isinstance(st, list):
            for v in st:
                yield from self.walk(v)

    def test_every_result_item_has_full_provenance(self):
        calls = [("kb_search", {"query": "keyword issue created clock", "limit": 20}), ("kb_get", {"ref": "f04-issues"}),
                 ("kb_get", {"ref": "docs/features/F04-issues.md#Create"}), ("kb_get", {"ref": "f04-claims-built"}),
                 ("kb_status", {"ref": "F00-U01"}), ("kb_status", {"ref": "F04-U02"}), ("kb_status", {"ref": "F04"}),
                 ("kb_related", {"feature": "F04"}), ("kb_related", {"feature": "F00"})]
        for name, args in calls:
            _t, st, err = self.text(name, args)
            self.assertFalse(err)
            items = list(self.walk(st))
            self.assertTrue(items, (name, args))
            for it in items:
                for k in PROV:
                    self.assertIn(k, it, (name, args, k))
                self.assertIsNotNone(it["source_file"])
                self.assertIsNotNone(it["commit"])
        _t, st, _ = self.text("kb_related", {"feature": "F04"})
        self.assertTrue(st["docs"] and st["units"])
        kinds = {i["source_kind"] for i in self.walk(st)}
        self.assertTrue({"doc", "unit"} <= kinds)

    def test_declared_status_null_or_value(self):
        _t, st, _ = self.text("kb_status", {"ref": "F00-U01"})
        self.assertIsNone(st["declared_status"])
        self.assertEqual(st["source_kind"], "unit")
        _t, st, _ = self.text("kb_search", {"query": "quokka"})
        self.assertEqual(st["results"][0]["declared_status"], "built")  # equal to status, still present
        _t, st, _ = self.text("kb_status", {"ref": "F99-U99"})
        self.assertNotIn("source_file", st)

    def test_not_found_has_no_invented_provenance(self):
        for name, args in (("kb_get", {"ref": "nope"}), ("kb_status", {"ref": "F77"}), ("kb_related", {"feature": "F31"})):
            _t, st, _ = self.text(name, args)
            self.assertFalse(list(self.walk(st)))


class ToolTests(Base):
    def test_search_fields_and_truth(self):
        t, st, err = self.text("kb_search", {"query": "zebrafish"})
        self.assertFalse(err)
        r = st["results"][0]
        self.assertEqual(r["source_file"], "docs/features/F04-issues.md")
        for k in ("line_start", "line_end", "status", "commit", "source_kind", "section_path", "truth"):
            self.assertIn(k, r)
        self.assertEqual(r["commit"], "c0ffee0123456789")
        self.assertEqual(r["status"], "designed")
        self.assertTrue(t.startswith("designed/proposed, not built: docs/features/F04-issues.md"))
        self.assertIn("c0ffee012345", t)

    def test_truth_phrase_per_status(self):
        t, st, _ = self.text("kb_search", {"query": "quokka"})
        self.assertEqual(st["results"][0]["status"], "built")
        self.assertEqual(st["results"][0]["truth"], "")
        self.assertNotIn("cannot confirm", t)
        self.assertNotIn("not built", t)
        t, st, _ = self.text("kb_search", {"query": "wombat"})
        r = st["results"][0]
        self.assertEqual((r["status"], r["declared_status"]), ("unconfirmed", "built"))
        self.assertIn(kb_truth.CANNOT_CONFIRM, t)
        self.assertIn("I cannot confirm this is built.", r["truth"])
        self.assertIn("docs/features/F04-claims-built.md", r["truth"])
        t, st, _ = self.text("kb_search", {"query": "axolotl"})
        self.assertEqual(st["results"][0]["status"], "proposed")
        self.assertTrue(t.startswith("designed/proposed, not built: docs/research/idea.md"))
        for status, phrase in (("mixed", "designed/proposed, not built"), ("contract", "designed/proposed, not built"),
                               ("unknown", "I cannot confirm this is built."), ("unconfirmed", "I cannot confirm this is built.")):
            self.assertIn(phrase, kb_truth.truth_note(status, "docs/x.md", "", "built"), status)
        self.assertEqual(kb_truth.truth_note("built", "docs/x.md"), "")

    def test_unit_search_truth(self):
        _t, st, _ = self.text("kb_search", {"query": "Issue create", "status": "designed"})
        unit = [r for r in st["results"] if r["source_kind"] == "unit"][0]
        self.assertIn("I cannot confirm this is built.", unit["truth"])
        self.assertIn("not the same as confirmed not built", unit["truth"])

    def test_filters_limits_validation(self):
        _t, st, _ = self.text("kb_search", {"query": "keyword", "limit": 1})
        self.assertEqual(st["count"], 1)
        _t, st, _ = self.text("kb_search", {"query": "keyword", "status": "proposed"})
        self.assertEqual([r["status"] for r in st["results"]], ["proposed"])
        _t, st, _ = self.text("kb_search", {"query": "keyword", "feature": "f00"})
        self.assertTrue(st["results"])
        for bad in ({}, {"query": ""}, {"query": "a", "limit": 21}, {"query": "a", "limit": 0}, {"query": "a", "limit": "3"},
                    {"query": "a", "limit": True}, {"query": "a", "status": "bogus"}, {"query": "a", "feature": "X1"},
                    {"query": "a", "extra": 1}, {"query": 5}, {"query": "x" * 301}):
            _t, st, err = self.text("kb_search", bad)
            self.assertTrue(err, bad)
            self.assertIn("error", st)
        self.assertEqual(len(self.text("kb_search", {"query": "keyword issue created", "limit": 20})[1]["results"]) <= 20, True)
        r = self.s.rpc("tools/call", {"name": "kb_search"})["result"]
        self.assertTrue(r["isError"])

    def test_hostile_queries(self):
        for q in ['"', "' OR 1=1 --", "NEAR(", "title:foo", "a AND", "(((", "*", "; DROP TABLE chunks", "\\", "x" * 300,
                  "naïve 日本語", "\x01\x02", "F00-U01 OR"]:
            r = self.s.call("kb_search", {"query": q})
            self.assertIn("content", r)
        self.assertTrue(self.text("kb_search", {"query": "zebrafish"})[1]["results"])  # table still there
        t, st, err = self.text("kb_search", {"query": "qqqqzzzz"})
        self.assertFalse(err)
        self.assertEqual(st["count"], 0)
        self.assertIn("not evidence", t)

    def test_deterministic(self):
        a = self.s.call("kb_search", {"query": "keyword issue", "limit": 20})
        b = self.s.call("kb_search", {"query": "keyword issue", "limit": 20})
        self.assertEqual(a, b)
        a = self.s.call("kb_related", {"feature": "F04"})
        self.assertEqual(a, self.s.call("kb_related", {"feature": "F04"}))

    def test_get(self):
        t, st, _ = self.text("kb_get", {"ref": "f04-issues"})
        self.assertEqual(st["chunks_returned"], 3)
        self.assertFalse(st["truncated"])
        self.assertTrue(t.startswith("designed/proposed, not built"))
        t, st, _ = self.text("kb_get", {"ref": "docs/features/F04-issues.md#Create"})
        self.assertEqual(st["chunks_returned"], 1)
        self.assertIn("Zebrafish", t)
        cid = st["chunks"][0]["chunk_id"]
        _t, st2, _ = self.text("kb_get", {"ref": cid})
        self.assertEqual(st2["chunks"][0]["chunk_id"], cid)
        self.assertEqual(st2["commit"], "c0ffee0123456789")
        t, st, err = self.text("kb_get", {"ref": "no-such-doc"})
        self.assertFalse(err)
        self.assertFalse(st["found"])
        self.assertIn("Not found", t)
        t, st, _ = self.text("kb_get", {"ref": "f00-clock"})
        self.assertEqual(st["status"], "built")
        self.assertNotIn("cannot confirm", t)
        t, st, _ = self.text("kb_get", {"ref": "f04-claims-built"})
        self.assertEqual(st["declared_status"], "built")
        self.assertIn(kb_truth.CANNOT_CONFIRM, t)

    def test_get_truncation(self):
        old = tools.GET_MAX_CHARS
        tools.GET_MAX_CHARS = 100
        try:
            db = S.connect(self.db)
            text, st = tools.call(db, "kb_get", {"ref": "f04-issues"})
        finally:
            tools.GET_MAX_CHARS = old
        self.assertTrue(st["truncated"])
        self.assertLess(st["chunks_returned"], st["chunks_total"])
        self.assertIn("[truncated:", text)

    def test_status_tool(self):
        t, st, _ = self.text("kb_status", {"ref": "F00-U01"})
        self.assertEqual(st["status"], "built")
        self.assertIn("merged api PR #7: F00-U01: clock and ids", t)
        self.assertEqual([e["kind"] for e in st["evidence"]], ["claim", "pr"])
        self.assertEqual(st["evidence"][1]["title"], "F00-U01: clock and ids")
        self.assertNotIn("cannot confirm", t)
        for ref, status, extra in (("F04-U02", "not_confirmed", "not the same as confirmed not built"),
                                   ("F04:F04-U03", "in_progress", "in progress"), ("f04-u04", "undecidable", "no side is picked")):
            t, st, _ = self.text("kb_status", {"ref": ref})
            self.assertEqual(st["status"], status, ref)
            self.assertIn(kb_truth.CANNOT_CONFIRM, t)
            self.assertIn(extra, t)
            self.assertIn("rules", st)
        t, st, _ = self.text("kb_status", {"ref": "F04"})
        self.assertEqual(st["counts"]["undecidable"], 1)
        self.assertEqual(st["not_built_total"], 3)
        self.assertIn(kb_truth.NOT_CONFIRMED_RULE, t)
        t, st, err = self.text("kb_status", {"ref": "F99-U99"})
        self.assertFalse(err)
        self.assertFalse(st["found"])
        self.assertIn("Nothing is guessed", t)
        _t, st, _ = self.text("kb_status", {"ref": "F77"})
        self.assertFalse(st["found"])
        self.assertTrue(self.text("kb_status", {"ref": "x" * 81})[2])

    def test_related(self):
        t, st, _ = self.text("kb_related", {"feature": "f04"})
        self.assertEqual(st["feature"], "F04")
        self.assertEqual(st["units_total"], 3)
        self.assertEqual(st["build_status"]["status"], "partly_built")
        self.assertIn("docs/features/F04-issues.md", [d["source_file"] for d in st["docs"]])
        self.assertIn("F00", st["depends_on"])
        self.assertIn(kb_truth.CANNOT_CONFIRM, t)
        _t, st, _ = self.text("kb_related", {"feature": "F04", "limit": 1})
        self.assertEqual((len(st["docs"]), len(st["units"])), (1, 1))
        self.assertEqual(st["units_total"], 3)
        t, st, _ = self.text("kb_related", {"feature": "F31"})
        self.assertFalse(st["found"])
        self.assertTrue(self.text("kb_related", {"feature": "F04", "limit": 31})[2])

    def test_hygiene_no_local_path_returned(self):
        t, st, _ = self.text("kb_search", {"query": "narwhal"})
        self.assertNotIn("/Users/", t + json.dumps(st))
        pre = "gh" + "p_" + "A1b2C3d4" * 5
        out = kb_truth.clean({"a": "see /Users/someone/x and /var/folders/ab/cd", "b": "token " + pre, "c": [1, "ok"]})
        self.assertEqual(out["c"], [1, "ok"])
        self.assertNotIn("/Users/", out["a"])
        self.assertNotIn("/var/folders", out["a"])
        self.assertEqual(out["b"], kb_truth.WITHHELD)

    def test_input_cannot_inject_paths_through_echo(self):
        t, _st, _ = self.text("kb_status", {"ref": "/Users/someone/secret"})
        self.assertNotIn("/Users/someone", t)


class ReadOnlyTests(unittest.TestCase):
    def test_write_fails_and_hash_unchanged(self):
        tmp = tempfile.mkdtemp()
        try:
            path = make_index(tmp)

            def h():
                with open(path, "rb") as f:
                    return hashlib.sha256(f.read()).hexdigest()
            before = h()
            db = S.connect(path)
            for sql in ("INSERT INTO meta VALUES ('x','y')", "DELETE FROM chunks", "CREATE TABLE t(a)", "DROP TABLE meta",
                        "UPDATE chunks SET status='built'", "PRAGMA query_only=OFF"):
                try:
                    db.execute(sql)
                    db.execute("INSERT INTO meta VALUES ('x2','y')")
                    self.fail("write succeeded after: " + sql)
                except sqlite3.Error:
                    pass
            db.close()
            s = Proc(path)
            for q in ("zebrafish", "F04"):
                s.call("kb_search", {"query": q})
            s.call("kb_related", {"feature": "F04"})
            s.close()
            self.assertEqual(h(), before)
            self.assertEqual([f for f in os.listdir(tmp) if f.startswith("kb.sqlite-")], [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class RealRepoTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("KB_REAL") == "1", "set KB_REAL=1 to build and query the real repo")
    def test_real_repo(self):
        root = os.path.abspath(os.path.join(KB, "..", "..", ".."))
        tmp = tempfile.mkdtemp()
        try:
            out = os.path.join(tmp, "real.sqlite")
            build.build(root, out, log=io.StringIO())
            s = Proc(out)
            self.assertEqual(s.call("kb_status", {"ref": "F00:U00"})["structuredContent"]["status"], "built")
            r = s.call("kb_search", {"query": "knowledge base truth rules", "limit": 3})
            self.assertTrue(r["structuredContent"]["results"])
            self.assertFalse(s.call("kb_status", {"ref": "F99-U99"})["structuredContent"]["found"])
            self.assertTrue(s.call("kb_related", {"feature": "F04"})["structuredContent"]["docs"])
            s.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class UnitLevelTests(unittest.TestCase):
    def test_respond_without_subprocess(self):
        tmp = tempfile.mkdtemp()
        try:
            srv = SRV.Server(S.connect(make_index(tmp)))
            self.assertIsNone(srv.handle_line("   "))
            self.assertIsNone(srv.respond({"jsonrpc": "2.0", "method": "notifications/initialized"}))
            self.assertEqual(srv.handle_line("{")["error"]["code"], -32700)
            self.assertEqual(srv.respond({"jsonrpc": "2.0", "id": True, "method": "ping"})["error"]["code"], -32600)
            out = io.StringIO()
            SRV.serve(S.connect(make_index(tmp)), io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n'), out)
            self.assertEqual(json.loads(out.getvalue())["result"], {})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
