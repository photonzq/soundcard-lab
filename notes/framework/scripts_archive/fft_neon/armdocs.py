"""Fetch pages from the Arm documentation-service JSON API and print their text.

Usage: python armdocs.py <doc_id> <version> <slug> [<slug> ...]
"""
import base64
import html
import json
import re
import sys
import urllib.request

BASE = "https://documentation-service.arm.com/documentation/"


def fetch(doc, ver, slug):
    url = f"{BASE}{doc}/{ver}/{slug}?lang=en"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read().decode("utf-8")
    return url, json.loads(raw)


def text_of(d):
    c = d.get("content")
    if not c:
        return ""
    c = base64.b64decode(c).decode("utf-8", errors="replace")
    c = re.sub(r"<(script|style).*?</\1>", "", c, flags=re.S)
    c = re.sub(r"<[^>]+>", " ", c)
    c = html.unescape(c)
    return re.sub(r"\s+", " ", c).strip()


def main():
    doc, ver = sys.argv[1], sys.argv[2]
    for slug in sys.argv[3:]:
        try:
            url, d = fetch(doc, ver, slug)
        except Exception as e:  # noqa: BLE001
            print(f"=== {slug}: ERROR {e}")
            continue
        print(f"=== {url}")
        print("label:", d.get("label"))
        t = text_of(d)
        print(t[:12000])
        extra = {k: v for k, v in d.items() if k not in ("content", "_links")}
        if extra.get("topics"):
            print("topics:", json.dumps(extra["topics"])[:4000])
        print()


if __name__ == "__main__":
    main()
