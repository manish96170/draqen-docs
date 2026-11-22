#!/usr/bin/env bash
# Regenerate everything in docs/db from docs/data-model/0[1-6]-*.md.
#   extract -> schema.json + EXTRACT-REPORT.md
#   diagrams -> README.md (index part), er/*.md, tables/*.md, relationships.md
#   explorer -> explorer/index.html (standalone, offline)
#   validate -> every Mermaid block (mermaid-cli via npx), the explorer (Playwright), the migration manifest lint and
#               the PostgreSQL 16 apply check of ddl/*.sql (docker, SKIP_DDL=1 skips)
# Usage: bash docs/db/build.sh [--no-validate]     (SKIP_MERMAID=1 / SKIP_TEST=1 skip one validation)
set -euo pipefail
cd "$(dirname "$0")"
VALIDATE=1
[ "${1:-}" = "--no-validate" ] && VALIDATE=0

echo "== 1/4 extract"
python3 extract.py
echo "== 1b manifest"
python3 migrations_manifest.py
echo "== 2/4 diagrams and reference docs"
python3 generate_diagrams.py
echo "== 3/4 explorer"
python3 build_explorer.py
if [ "$VALIDATE" -eq 1 ]; then
  echo "== 4/4 validate"
  python3 -c "import json; d=json.load(open('schema.json')); assert d['tables'], 'no tables'; print('schema.json ok:', len(d['tables']), 'tables')"
  python3 migrations_manifest.py --check
  if [ "${SKIP_DDL:-0}" != "1" ] && command -v docker >/dev/null 2>&1; then python3 ddl-check/check.py; else echo "ddl-check skipped (no docker or SKIP_DDL=1)"; fi
  if [ "${SKIP_MERMAID:-0}" != "1" ]; then python3 validate_mermaid.py; fi
  if [ "${SKIP_TEST:-0}" != "1" ]; then node test_explorer.js; fi
else
  echo "== 4/4 validate skipped"
fi
echo "done: open docs/db/explorer/index.html"
