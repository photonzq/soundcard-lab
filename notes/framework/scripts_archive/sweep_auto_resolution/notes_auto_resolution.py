"""hp_dsa_comparison.md, item 1 of the suggested order (the stepped sine with automatic resolution and level): how the
HP 3563A's auto resolution works, from its operating manual (D10 p. 5-29, Figure 5-12, read from the scanned PDF of
hp_dsa_findings.md's source table, hash 5b3574267c5e), and that its spacing follows the device's response rather than a
fixed law of frequency; the item reflowed to 120 characters (reflow_section100.py's rules, its words otherwise
unchanged). Also this folder's rows in scripts_archive/README.md.

apply_note(text) and apply_readme(text) are also used on the committed versions of the two files, so that a commit
carries these changes alone (commit_auto_resolution.py).

Run:  python notes_auto_resolution.py      (edits ../../hp_dsa_comparison.md and ../README.md in place)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "modulation"))
from reflow_section100 import tokens, wrap  # noqa: E402

NOTE = HERE.parent.parent / "hp_dsa_comparison.md"
README = HERE.parent / "README.md"

ANCHOR = "and from refining the steps where the response changes fast."
ADDED = (" The 3563A's auto resolution shows how (D10 p. 5-29, Figure 5-12): it compares each point with the one before, and "
         "where the response changed by more than 2 dB it measures again at a finer spacing, by a factor based on the "
         "transfer function's variance, up to 100 times the resolution set with RESLTN, which stays the coarsest spacing "
         "used; where the change is smaller, it sets the spacing to anticipate the change at the next point. The manual "
         "gives the reason: a narrow resonance is not skipped, and the whole sweep does not pay for a resolution that "
         "only parts of it need. The spacing thus follows the device's response, not a fixed law of frequency such as "
         "so many points per decade.")

README_ROWS = """
## Automatic resolution of a stepped sine, as the HP 3563A has it (`sweep_auto_resolution/`, hp_dsa_comparison.md item 1)

| Script | What it did | Status |
|---|---|---|
| `sweep_auto_resolution/notes_auto_resolution.py` | hp_dsa_comparison.md, item 1 of the suggested order: the HP 3563A's auto resolution (D10 p. 5-29, Figure 5-12) and that its spacing follows the response, not a fixed law of frequency; the item reflowed to 120 characters; these rows. | Historical |
| `sweep_auto_resolution/commit_auto_resolution.py` | The commit of that note and these scripts through a temporary index, the two shared files as the committed versions with these changes alone. | Historical |
"""


def apply_note(text):
    lines = text.split("\n")
    k = next(i for i, ln in enumerate(lines) if ln.startswith("1. **Stepped sine with automatic resolution and level.**"))
    b = k
    while b + 1 < len(lines) and lines[b + 1].startswith("   ") and lines[b + 1].strip():
        b += 1
    item = " ".join(ln.strip() for ln in lines[k:b + 1])[len("1. "):]
    flat = " ".join(item.split())
    if flat.count(ANCHOR) != 1 or "auto resolution shows how" in flat:
        raise SystemExit("item 1 not as expected")
    new_item = flat.replace(ANCHOR, ANCHOR + ADDED)
    new_lines = wrap(tokens(new_item), "1. ", "   ")
    if (" ".join(new_lines)).split() != ("1. " + new_item).split():
        raise SystemExit("the reflow changed the words")
    return "\n".join(lines[:k] + new_lines + lines[b + 1:])


def apply_readme(text):
    if "(`sweep_auto_resolution/`," in text:
        raise SystemExit("the README rows are already there")
    if not text.endswith("\n"):
        text += "\n"
    return text + README_ROWS


def eol(path):
    return "\r\n" if b"\r\n" in path.read_bytes()[:100000] else "\n"


if __name__ == "__main__":
    note = NOTE.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    new_note = apply_note(note)
    new_readme = apply_readme(readme)
    NOTE.write_text(new_note, encoding="utf-8", newline=eol(NOTE))
    README.write_text(new_readme, encoding="utf-8", newline=eol(README))
    print(f"note: {len(note.splitlines())} -> {len(new_note.splitlines())} lines; README: "
          f"{len(readme.splitlines())} -> {len(new_readme.splitlines())} lines")
