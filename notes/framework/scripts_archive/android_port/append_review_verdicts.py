"""Appends this work's verdicts (review_verdicts.md beside this script) as the last section of
notes/framework/android_aaudio_review.md, "Verdicts and outcomes", refusing if that section stands there already.
Line ends are kept as the review has them.

    python append_review_verdicts.py <path of android_aaudio_review.md>
"""
import os
import sys

PATH = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
raw = open(PATH, "rb").read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
section = open(os.path.join(HERE, "review_verdicts.md"), encoding="utf-8").read().replace("\r\n", "\n").strip("\n")
if "\n## Verdicts and outcomes\n" in text:
    sys.exit("the review holds its verdicts already")
text = text.rstrip("\n") + "\n\n" + section + "\n"
out = text.replace("\n", "\r\n") if crlf else text
open(PATH + ".tmp", "wb").write(out.encode("utf-8"))
os.replace(PATH + ".tmp", PATH)
print(f"the verdicts appended to the review ({'CRLF' if crlf else 'LF'})")
