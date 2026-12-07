"""List PDFs with page count, sha256 prefix, metadata and first-page text snippet.

Usage: python -I pdfinfo.py <pdf_dir>
"""
import sys
import os
import hashlib

# -I drops the user site-packages folder where PyMuPDF lives; append it explicitly.
sys.path.append(os.path.join(os.environ.get("APPDATA", ""), "Python", "Python313", "site-packages"))
import pymupdf  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
d = sys.argv[1]
for f in sorted(os.listdir(d)):
    if not f.lower().endswith(".pdf"):
        continue
    p = os.path.join(d, f)
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
    try:
        doc = pymupdf.open(p)
        md = doc.metadata or {}
        t = doc[0].get_text()[:150].replace("\n", " ")
        print(f"{f:45s} pages={doc.page_count:4d} sha={h} title={md.get('title')!r} author={md.get('author')!r} creator={md.get('creator')!r} producer={md.get('producer')!r} cdate={md.get('creationDate')!r}")
        print(f"    first text: {t!r}")
    except Exception as e:
        print(f"{f:45s} ERROR {e}")
