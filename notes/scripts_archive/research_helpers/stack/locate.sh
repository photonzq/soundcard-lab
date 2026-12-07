#!/usr/bin/env bash
# Print file:line locators for key statements, so the exact wording can be
# lifted from the saved copies. Usage: bash locate.sh <specfile>
# Spec lines: <id>|<path relative to downloads/>|<extended regex>
BASE="${BASE:-../../../sources/stack}"  # folder with the downloads; override with BASE=...
while IFS='|' read -r id rel rx; do
  [ -z "$id" ] && continue
  case "$id" in \#*) continue;; esac
  ln=$(grep -n -m1 -E "$rx" "$BASE/$rel" | cut -d: -f1)
  echo "$id	$rel:${ln:-NOT_FOUND}"
done < "$1"
