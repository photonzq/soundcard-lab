#!/usr/bin/env bash
# Fetch a list of pages with curl into per-group folders under downloads/.
# Usage: bash fetch.sh <listfile>
# List file lines: <group> <name> <url>   (lines starting with # are ignored)
# Each page is saved as downloads/<group>/<name>.html (or keeps .pdf/.txt/.md/.json ext if url ends so).
BASE="${BASE:-../../../sources/stack}"  # folder with the downloads; override with BASE=...
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
while read -r group name url; do
  [ -z "$group" ] && continue
  case "$group" in \#*) continue;; esac
  mkdir -p "$BASE/$group"
  ext="html"
  case "$url" in
    *.pdf) ext="pdf";;
    *.txt|*LICENSE|*LICENCE|*COPYING|*LICENSE.md|*license) ext="txt";;
    *.md) ext="md";;
    *api.github.com*) ext="json";;
    *.h|*.c|*.cpp|*.hpp) ext="src";;
  esac
  out="$BASE/$group/$name.$ext"
  code=$(curl -sL --compressed -A "$UA" -o "$out" -w "%{http_code}" --max-time 60 "$url")
  size=$(wc -c < "$out" 2>/dev/null)
  echo "$code	$size	$group/$name.$ext	$url"
done < "$1"
