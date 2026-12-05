#!/bin/bash
# Removes ONLY the containers and networks recorded in .s9created by this folder's scripts (exact names, no prune).
cd "$(dirname "$0")"
source ./common.sh --no-env
[ -f .s9created ] || { echo "nothing recorded"; rm -f .s9env; exit 0; }
grep '^container ' .s9created | cut -d' ' -f2 | while read -r n; do s9_rm_container "$n"; done
grep '^network ' .s9created | cut -d' ' -f2 | while read -r n; do s9_rm_network "$n"; done
rm -rf .s9env .s9created .s9locks .s9moves
