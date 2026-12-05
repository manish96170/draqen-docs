#!/bin/bash
# Removes ONLY the containers and networks recorded in .s9created by this folder's scripts (exact names, no prune).
cd "$(dirname "$0")"
[ -f .s9created ] || { echo "nothing recorded"; rm -f .s9env; exit 0; }
SRC=${SRC:-dqs9-none}; DST=${DST:-dqs9-none}; export SRC DST
source ./common.sh 2>/dev/null || true
grep '^container ' .s9created | cut -d' ' -f2 | while read -r n; do s9_rm_container "$n"; done
grep '^network ' .s9created | cut -d' ' -f2 | while read -r n; do s9_rm_network "$n"; done
rm -f .s9env .s9created
