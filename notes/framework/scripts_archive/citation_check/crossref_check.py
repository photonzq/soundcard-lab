"""Look up each DOI the DSP-core comments cite in Crossref and print its metadata (no e-mail sent)."""
import json
import sys
import urllib.parse
import urllib.request

DOIS = [
    "10.1145/2660193.2660195",            # SplitMix64
    "10.1007/BF02163331",                 # Martin, Peters, Wilkinson hqr
    "10.1109/TASSP.1976.1162830",         # Knapp & Carter
    "10.17743/jaes.2015.0071",            # Novak, Lotton, Simon
    "10.1007/BF01397083",                 # Dekker
    "10.1090/S0025-5718-1973-0329236-7",  # Aberth
    "10.1137/S1064827595289108",          # Branch, Coleman, Li
    "10.1137/0106005",                    # Hestenes
    "10.1137/S00361445024180",            # Moler & Van Loan 2003
    "10.1109/TAC.1978.1101743",           # Van Loan 1978
    "10.1121/1.1909343",                  # Schroeder 1965
    "10.1119/1.3614039",                  # Bechhoefer 2011
    "10.1137/09074721X",                  # Al-Mohy & Higham 2009 (SciPy expm)
    "10.1109/89.661479",                  # Kirkeby et al. 1998
    "10.1137/030601818",                  # Ogita, Rump, Oishi 2005
]

QUERIES = [
    "Rutishauser The Jacobi method for real symmetric matrices Numerische Mathematik 1966",
    "Lundeby Vigran Bietz Vorlander Uncertainties of measurements in room acoustics",
    "Ehrlich A modified Newton method for polynomials 1967",
]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "refcheck/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def show(m):
    authors = ", ".join(f"{a.get('given', '')} {a.get('family', '')}".strip() for a in m.get("author", []))
    date = m.get("issued", {}).get("date-parts", [[None]])[0]
    print(f"  title:   {' '.join(m.get('title', ['?']))}")
    print(f"  authors: {authors}")
    print(f"  journal: {' / '.join(m.get('container-title', []))}  vol {m.get('volume')}  issue {m.get('issue')}  "
          f"pages {m.get('page')}  issued {date}")
    print(f"  DOI:     {m.get('DOI')}")


for doi in DOIS:
    print(f"== {doi}")
    try:
        show(get("https://api.crossref.org/works/" + urllib.parse.quote(doi))["message"])
    except Exception as e:
        print(f"  FAIL {e}")

for q in QUERIES:
    print(f"== query: {q}")
    try:
        items = get("https://api.crossref.org/works?rows=3&query.bibliographic=" + urllib.parse.quote(q))["message"]["items"]
        for m in items:
            show(m)
            print("  --")
    except Exception as e:
        print(f"  FAIL {e}")
sys.stdout.flush()
