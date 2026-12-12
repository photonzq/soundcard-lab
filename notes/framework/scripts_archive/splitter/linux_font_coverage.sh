#!/bin/bash
# For each code point (hex, one per line on stdin): the number of installed font families holding it, and whether
# Noto Sans, DejaVu Sans Mono and Noto Sans Math do.
while read -r c; do
  [ -z "$c" ] && continue
  case "$c" in e[0-9a-f][0-9a-f][0-9a-f]) continue;; esac
  n=$(fc-list ":charset=$c" family | sort -u | wc -l)
  ns=$(fc-list ":family=Noto Sans:charset=$c" family | wc -l)
  dm=$(fc-list ":family=DejaVu Sans Mono:charset=$c" family | wc -l)
  nm=$(fc-list ":family=Noto Sans Math:charset=$c" family | wc -l)
  echo "$c $n $ns $dm $nm"
done
