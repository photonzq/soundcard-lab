"""Summarise saved GitHub API JSON (repo + releases) for each library.

Usage: python -I gh_summary.py <downloads/gh folder>
Prints licence, archived flag, last push, default branch and the newest
releases (tag, name, published date, prerelease flag). Standard library only.
"""
import glob
import json
import os
import sys

folder = sys.argv[1]
for repo_file in sorted(glob.glob(os.path.join(folder, "*_repo.json"))):
    base = repo_file[: -len("_repo.json")]
    r = json.load(open(repo_file, encoding="utf-8"))
    lic = r.get("license") or {}
    print(f"== {r.get('full_name')} | licence: {lic.get('spdx_id')} ({lic.get('name')}) | archived: {r.get('archived')}"
          f" | pushed: {r.get('pushed_at')} | default: {r.get('default_branch')} | desc: {r.get('description')}")
    rel_file = base + "_releases.json"
    if os.path.exists(rel_file):
        rel = json.load(open(rel_file, encoding="utf-8"))
        if isinstance(rel, list):
            if not rel:
                print("   releases: none published on GitHub")
            for x in rel[:5]:
                print(f"   release: {x.get('tag_name')} | {x.get('name')} | published {x.get('published_at')} | pre={x.get('prerelease')}")
        else:
            print("   releases: unexpected", str(rel)[:200])
