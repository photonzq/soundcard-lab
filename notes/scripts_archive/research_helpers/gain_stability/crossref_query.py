"""Query the Crossref REST API (no mailto, generic User-Agent).

Usage:
  python -I crossref_query.py search "<free text>" [rows]
  python -I crossref_query.py doi <doi> [<doi> ...]
Prints DOI, year, container, first page, title, first author.
"""
import json
import sys
import urllib.parse
import urllib.request

UA = "generic-research-client/1.0"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def show(item):
    year = None
    for k in ("published-print", "published-online", "issued"):
        if k in item and item[k].get("date-parts"):
            year = item[k]["date-parts"][0][0]
            break
    auth = item.get("author", [{}])
    a0 = (auth[0].get("family", "") + ", " + auth[0].get("given", "")) if auth else ""
    print(
        f"{item.get('DOI')} | {year} | {(item.get('container-title') or [''])[0]} | "
        f"vol {item.get('volume','')} p {item.get('page','')} | "
        f"{(item.get('title') or [''])[0]} | {a0}"
    )


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    mode = sys.argv[1]
    if mode == "search":
        rows = int(sys.argv[3]) if len(sys.argv) > 3 else 8
        q = urllib.parse.quote(sys.argv[2])
        data = get(f"https://api.crossref.org/works?query.bibliographic={q}&rows={rows}")
        for it in data["message"]["items"]:
            show(it)
    elif mode == "doi":
        for doi in sys.argv[2:]:
            try:
                data = get("https://api.crossref.org/works/" + urllib.parse.quote(doi))
                show(data["message"])
            except Exception as exc:  # noqa: BLE001
                print(f"{doi} | ERROR {exc}")


if __name__ == "__main__":
    main()
