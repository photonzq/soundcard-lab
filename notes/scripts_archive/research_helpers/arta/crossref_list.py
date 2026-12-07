"""List Crossref search results (DOI, year, type, container, authors, title).

Usage: python -I crossref_list.py <crossref_json> [author_substring]
Only items with an author whose family name contains author_substring
(case-insensitive) are printed when the filter is given.
"""
import sys
import json


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fn = sys.argv[1]
    flt = sys.argv[2].lower() if len(sys.argv) > 2 else None
    data = json.load(open(fn, encoding="utf-8"))
    items = data.get("message", {}).get("items", [])
    for it in items:
        authors = it.get("author", [])
        names = ["%s %s" % (a.get("given", ""), a.get("family", "")) for a in authors]
        if flt and not any(flt in a.get("family", "").lower() for a in authors):
            continue
        year = None
        try:
            year = it["issued"]["date-parts"][0][0]
        except Exception:
            pass
        print("%s | %s | %s | %s | %s | %s" % (
            it.get("DOI"), year, it.get("type"),
            "; ".join(it.get("container-title", []) or []),
            ", ".join(names),
            " ".join(it.get("title", []) or [])))


if __name__ == "__main__":
    main()
