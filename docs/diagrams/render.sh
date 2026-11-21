#!/usr/bin/env bash
# Render every Mermaid block in diagrams/*.md to SVG and PNG with mermaid-cli.
# Usage: ./render.sh [--check] [--format svg|png|both] [--out DIR] [file.md ...]
#   --check   only validate syntax (renders to a temp dir, prints failures, exit 1 on error)
# Needs Node. Uses `mmdc` from PATH, else `npx -y @mermaid-js/mermaid-cli`.
# Set PUPPETEER_EXECUTABLE_PATH to use an installed Chrome instead of downloading one.
set -uo pipefail

cd "$(dirname "$0")"
FORMAT=both
OUT=rendered
CHECK=0
FILES=()
while [ $# -gt 0 ]; do
  case "$1" in
    --check) CHECK=1 ;;
    --format) FORMAT="$2"; shift ;;
    --out) OUT="$2"; shift ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) FILES+=("$1") ;;
  esac
  shift
done
[ ${#FILES[@]} -eq 0 ] && FILES=(A[0-9][0-9]-*.md)

if command -v mmdc >/dev/null 2>&1; then
  MMDC=(mmdc)
elif command -v npx >/dev/null 2>&1; then
  MMDC=(npx -y @mermaid-js/mermaid-cli)
else
  echo "mermaid-cli not available: install Node, then 'npm i -g @mermaid-js/mermaid-cli'" >&2
  exit 2
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
[ "$CHECK" -eq 1 ] && FORMAT=svg && OUT="$TMP/out"
mkdir -p "$OUT"

PCFG="$TMP/puppeteer.json"
echo '{"args":["--no-sandbox"]}' > "$PCFG"

fail=0
total=0
for f in "${FILES[@]}"; do
  base="$(basename "$f" .md)"
  # split the markdown into one .mmd file per mermaid block
  awk -v dir="$TMP" -v base="$base" '
    /^```mermaid/ { n++; inb=1; fn=sprintf("%s/%s-%02d.mmd", dir, base, n); next }
    /^```/ && inb { inb=0; close(fn); next }
    inb { print > fn }
  ' "$f"
  for m in "$TMP/$base"-*.mmd; do
    [ -e "$m" ] || continue
    name="$(basename "$m" .mmd)"
    total=$((total+1))
    for fmt in svg png; do
      case "$FORMAT" in both) ;; "$fmt") ;; *) continue ;; esac
      if "${MMDC[@]}" -q -p "$PCFG" -i "$m" -o "$OUT/$name.$fmt" ${fmt:+-b transparent} >"$TMP/log" 2>&1; then
        :
      else
        echo "FAIL $name.$fmt"; sed 's/^/    /' "$TMP/log" | head -15
        fail=$((fail+1))
        break
      fi
    done
  done
done

echo "diagrams: $total, failures: $fail"
[ "$CHECK" -eq 0 ] && echo "output in $OUT/"
[ "$fail" -eq 0 ]
