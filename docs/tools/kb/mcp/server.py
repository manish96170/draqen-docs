#!/usr/bin/env python3
"""Read-only MCP stdio server over the KB-1 index (JSON-RPC 2.0, newline-delimited). Python 3 standard library only.

Usage: python3 docs/tools/kb/mcp/server.py --db PATH_TO_INDEX.sqlite   (or env DRAQEN_KB_INDEX)
Only protocol messages go to stdout; logs go to stderr. No network. See docs/tools/kb/mcp/README.md.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "index"))
import search as S  # noqa: E402
import tools  # noqa: E402

SUPPORTED = ["2025-06-18", "2024-11-05"]
SERVER_INFO = {"name": "draqen-kb", "title": "Draqen knowledge base (read-only)", "version": "1.0.0"}
MAX_LINE = 1_000_000
INSTRUCTIONS = ("Read-only search over the Draqen engineering knowledge. Every answer names its source file, section, status and "
                "commit. When status is not built the answer says 'designed/proposed, not built' or 'I cannot confirm this is built'; "
                "repeat that caveat to the user.")
MISSING_DB = ("KB index not found or unreadable: %s. Build it with: python3 docs/tools/kb/index/build.py --docs-root . --out kb-index.sqlite, "
              "or download the CI artifact: gh run download --repo manish96170/draqen-docs --name kb-index (workflow kb-index.yml), "
              "then pass --db PATH or set DRAQEN_KB_INDEX.")


def log(msg):
    print("draqen-kb: " + msg, file=sys.stderr, flush=True)


class Server:
    def __init__(self, db):
        self.db = db
        self.version = SUPPORTED[0]

    def respond(self, req):
        """Return the response dict for a request, or None for notifications and responses."""
        if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
            return _err(req.get("id") if isinstance(req, dict) else None, -32600, "Invalid Request")
        method, rid = req.get("method"), req.get("id")
        if not isinstance(method, str):
            return None if "method" not in req and "id" in req and ("result" in req or "error" in req) else \
                _err(rid, -32600, "Invalid Request: method must be a string")
        notification = "id" not in req
        if notification:
            return None
        if rid is not None and (not isinstance(rid, (str, int)) or isinstance(rid, bool)):
            return _err(None, -32600, "Invalid Request: id must be a string, a number or null")
        params = req.get("params")
        if params is not None and not isinstance(params, dict):
            return _err(rid, -32602, "Invalid params: params must be an object")
        params = params or {}
        if method == "initialize":
            want = params.get("protocolVersion")
            self.version = want if want in SUPPORTED else SUPPORTED[0]
            return _ok(rid, {"protocolVersion": self.version, "capabilities": {"tools": {"listChanged": False}},
                             "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS})
        if method == "ping":
            return _ok(rid, {})
        if method == "tools/list":
            return _ok(rid, {"tools": tools.TOOLS})
        if method == "tools/call":
            name = params.get("name")
            if name not in tools.SPECS:
                return _err(rid, -32602, "Unknown tool: %s" % (name if isinstance(name, str) else "?"))
            try:
                text, structured = tools.call(self.db, name, params.get("arguments"))
                return _ok(rid, {"content": [{"type": "text", "text": text}], "structuredContent": structured, "isError": False})
            except tools.ToolError as e:
                return _ok(rid, _tool_error(str(e)))
            except Exception as e:  # keep the server alive on any bug or database error
                log("tool %s failed: %s: %s" % (name, type(e).__name__, e))
                return _ok(rid, _tool_error("internal error while running %s" % name))
        return _err(rid, -32601, "Method not found: %s" % method)

    def handle_line(self, line):
        line = line.strip()
        if not line:
            return None
        if len(line) > MAX_LINE:
            return _err(None, -32600, "Request too large (maximum %d characters)" % MAX_LINE)
        try:
            msg = json.loads(line)
        except ValueError:
            return _err(None, -32700, "Parse error")
        if isinstance(msg, list):
            return _err(None, -32600, "Batch requests are not supported")
        return self.respond(msg)


def _tool_error(text):
    return {"content": [{"type": "text", "text": "Error: " + text}], "structuredContent": {"error": text}, "isError": True}


def _ok(rid, result):
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _err(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def serve(db, stdin, stdout):
    srv = Server(db)
    while True:
        line = stdin.readline(MAX_LINE + 2)
        if not line:
            return 0
        if len(line) > MAX_LINE and not line.endswith("\n"):
            while True:  # discard the rest of the oversized line
                rest = stdin.readline(MAX_LINE)
                if not rest or rest.endswith("\n"):
                    break
            out = _err(None, -32600, "Request too large (maximum %d characters)" % MAX_LINE)
        else:
            out = srv.handle_line(line)
        if out is not None:
            stdout.write(json.dumps(out, ensure_ascii=True, separators=(",", ":")) + "\n")
            stdout.flush()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read-only MCP stdio server over the Draqen KB index.")
    ap.add_argument("--db", default=os.environ.get("DRAQEN_KB_INDEX"), help="path to the kb-index SQLite file (or env DRAQEN_KB_INDEX)")
    a = ap.parse_args(argv)
    path = a.db
    if not path or not os.path.isfile(path):
        log(MISSING_DB % ("no path given" if not path else "file does not exist"))
        return 2
    try:
        db = S.connect(path)
        db.execute("SELECT 1 FROM chunks LIMIT 1").fetchone()
    except Exception as e:
        log(MISSING_DB % type(e).__name__)
        return 2
    log("serving %s (read-only)" % os.path.basename(path))
    return serve(db, sys.stdin, sys.stdout)


if __name__ == "__main__":
    sys.exit(main())
