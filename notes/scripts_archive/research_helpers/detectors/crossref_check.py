"""Check DOIs and look up bibliographic queries on the Crossref REST API.

No e-mail or personal identifier is sent; generic User-Agent only.
Usage: python -I crossref_check.py
"""
import json, sys, time, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
UA = {"User-Agent": "generic-literature-check/1.0"}

DOIS = [
    "10.1016/0029-554X(72)90828-2",   # Goulding 1972
    "10.1146/annurev.ns.38.120188.001245",  # Radeka 1988
    "10.1016/0168-9002(94)91011-1",   # Jordanov & Knoll 1994
    "10.1063/1.1144293",              # Bertuccio & Pullia 1993
    "10.1016/0168-9002(94)91652-7",   # Jordanov et al 1994 NIM A 353
    "10.1016/j.nima.2007.10.043",     # Mazziotta 2008
    "10.1016/j.nima.2007.03.020",     # Lowe & Sareen 2007
    "10.1109/TNS.2015.2513602",       # Bertuccio et al 2016
    "10.1109/TNS.2004.832577",        # Tan et al 2004
    "10.1063/1.4803440",              # Alekhin et al 2013
]
QUERIES = [
    "Gatti Sampietro Manfredi Optimum filters for detector charge measurements in presence of 1/f noise 1990",
    "Salathe Kihm Optimized digital filtering techniques for radiation detection with HPGe detectors",
    "Wunschek Temperature dependencies of the energy and time resolution of silicon drift detectors",
    "Dilillo ground calibration of the HERMES-Pathfinder payload flight models",
    "Hawrami Growth and Evaluation of Improved CsI:Tl and NaI:Tl Scintillators",
    "Leviner A Segmented Enriched N-type Germanium Detector for Neutrinoless Double Beta-Decay Experiments",
    "Goulding Landis Signal processing for semiconductor detectors 1982",
]


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def short(m):
    t = (m.get("title") or [""])[0]
    c = (m.get("container-title") or [""])[0]
    y = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
    a = ", ".join(x.get("family", "") for x in (m.get("author") or [])[:4])
    return f"{a} | {t} | {c} {m.get('volume','')}:{m.get('page','')} ({y}) | doi:{m.get('DOI')}"


for d in DOIS:
    try:
        m = get("https://api.crossref.org/works/" + urllib.parse.quote(d))["message"]
        print("OK  ", short(m))
    except Exception as e:
        print("FAIL", d, e)
    time.sleep(1)

for q in QUERIES:
    try:
        r = get("https://api.crossref.org/works?rows=2&query.bibliographic=" + urllib.parse.quote(q))
        for m in r["message"]["items"]:
            print("Q   ", q[:40], "->", short(m))
    except Exception as e:
        print("QFAIL", q, e)
    time.sleep(1)
