#!/usr/bin/env bash
# Print the article body of converted Microsoft Learn text files:
# from the first "# " heading through the "Last updated on" date line.
# Usage: bash body.sh file1.txt [file2.txt ...]
for f in "$@"; do
  echo "=== $(basename "$f")"
  awk '/^# /{p=1} p{print} /^Last updated on/{getline; print; exit}' "$f" | grep -v '^$' \
    | grep -v -E '^(Summarize this article for me|##|In this article|Yes|No|Need help with this topic\?|Suggest a fix\?|Last updated on)$'
done
