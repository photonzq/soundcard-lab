"""The manual's title as metadata.yaml gives it (read with PyYAML) and as a build gives it: the <title> element and the
title heading of a built HTML file. First typed inline when the user chose the title "User's Manual for soundcardlab";
the build was the README's HTML command with its output in a scratch folder (pandoc makes the apostrophe typographic).

Usage: python title_check.py <manual folder> [built HTML]
"""
import re
import sys

import yaml

folder = sys.argv[1]
print("metadata.yaml:", yaml.safe_load(open(f"{folder}/metadata.yaml", encoding="utf-8"))["title"])
if len(sys.argv) > 2:
    html = open(sys.argv[2], encoding="utf-8").read()
    for pattern in (r"<title>[^<]*</title>", r'<h1 class="title">[^<]*</h1>'):
        found = re.search(pattern, html)
        print("built:", found.group(0) if found else "(none)")
