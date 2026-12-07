#!/usr/bin/env bash
# Download archived copies of public PDFs from the Internet Archive (raw "id_" mode).
# Usage: wayback_get.sh <outdir> <url1> [url2 ...]
# Generic browser-like User-Agent, no personal identifiers.
out="$1"; shift
mkdir -p "$out"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
for u in "$@"; do
  f=$(basename "${u%%\?*}")
  code=$(curl -sL -A "$UA" -o "$out/$f" -w "%{http_code} %{content_type} %{size_download}" "https://web.archive.org/web/2026id_/$u")
  echo "$code $f"
  sleep 2
done
