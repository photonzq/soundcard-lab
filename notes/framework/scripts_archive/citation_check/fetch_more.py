"""Fetch a second batch of cited pages into the download folder (usage: python fetch_more.py <download_dir>)."""
import os
import re
import sys
import urllib.request

URLS = {
    "splitmix64.c": "https://prng.di.unimi.it/splitmix64.c",
    "aands_887.htm": "https://personal.math.ubc.ca/~cbm/aands/page_887.htm",
    "aands_916.htm": "https://personal.math.ubc.ca/~cbm/aands/page_916.htm",
    "bode_search.json": "https://archive.org/advancedsearch.php?q=bode+network+analysis+feedback+amplifier&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=year&rows=20&output=json",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "refcheck/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, url in URLS.items():
        try:
            data = fetch(url)
            open(os.path.join(out, name), "wb").write(data)
            print(f"ok   {name:20s} {len(data):8d}  {url}")
            if name.endswith(".htm"):
                for img in re.findall(rb'src="([^"]+\.(?:gif|png|jpg))"', data, re.I):
                    iurl = url.rsplit("/", 1)[0] + "/" + img.decode()
                    try:
                        idata = fetch(iurl)
                        iname = name.replace(".htm", "_" + os.path.basename(img.decode()))
                        open(os.path.join(out, iname), "wb").write(idata)
                        print(f"ok   {iname:20s} {len(idata):8d}  {iurl}")
                    except Exception as e:
                        print(f"FAIL image {iurl} {e}")
        except Exception as e:
            print(f"FAIL {name:20s} {e}  {url}")


if __name__ == "__main__":
    main()
