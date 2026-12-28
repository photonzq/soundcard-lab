"""Fetch metadata pages for citations without a DOI and print the lines that carry the bibliographic data.

Usage: python fetch_meta.py <download_dir>
"""
import os
import re
import sys
import urllib.request

PAGES = {
    "aes_2173.html": ("https://www.aes.org/e-lib/browse.cfm?elib=2173", [r"Loudspeakers", r"Volume", r"pp\.", r"Part"]),
    "aes_2174.html": ("https://www.aes.org/e-lib/browse.cfm?elib=2174", [r"Loudspeakers", r"Volume", r"pp\.", r"Part"]),
    "aes_2066.html": ("https://www.aes.org/e-lib/browse.cfm?elib=2066", [r"Radiator", r"Volume", r"pp\.", r"Small"]),
    "aes_10211.html": ("https://www.aes.org/e-lib/browse.cfm?elib=10211", [r"Swept", r"Convention", r"Paper Number", r"5093", r"Farina"]),
    "ingenta_aaua_81_4.html": ("https://www.ingentaconnect.com/content/dav/aaua/1995/00000081/00000004",
                               [r"Lundeby", r"Uncertaint", r"pp\.", r"344"]),
    "iec61672_preview.pdf": ("https://www.vde-verlag.de/iec-normen/preview-pdf/info_iec61672-1%7Bed2.0%7Db.pdf", []),
    "OgRuOi05.pdf": ("https://www.tuhh.de/ti3/paper/rump/OgRuOi05.pdf", []),
}


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, (url, pats) in PAGES.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 refcheck/1.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read()
            open(os.path.join(out, name), "wb").write(data)
            print(f"ok   {name:26s} {len(data):8d}  {url}")
            if pats:
                text = re.sub(r"<[^>]+>", " ", data.decode("utf-8", "replace"))
                text = re.sub(r"[ \t\r]+", " ", text)
                seen = set()
                for line in text.split("\n"):
                    line = line.strip()
                    if line and line not in seen and any(re.search(p, line) for p in pats) and len(line) < 400:
                        seen.add(line)
                        print("     |", line[:300])
        except Exception as e:
            print(f"FAIL {name:26s} {e}  {url}")


if __name__ == "__main__":
    main()
