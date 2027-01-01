r"""Plan Section 29.10 (No calibration, as built) and the notes that describe the file operation clear:

- framework_plan.md: section29_10.md, beside this script, inserted after 29.9 (before "## 30. "), wrapped at 120
  columns by fft_neon/notes_section158.py's renderer.
- interfaces.md, Section 22.4: the `file` row names `clear` and what it does; Section 22.5: the file panel asks before
  No calibration too (the paragraph's lines rewrapped at 120 columns).
- calibration_file_format.md, Section 4.1: current.txt is removed by No calibration; what New and No calibration leave
  for the next start.
- preset_file_format.md, Table 3 and Section 5.3: an empty `calibration` puts no calibration in force.

Idempotent: each edit is skipped when its result is already in its file; an anchor found other than once stops the
script before anything is written. Each file keeps its line endings.

Usage: python notes_clear_button.py <repository root>"""
import re
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fft_neon"))
from notes_section158 import render  # noqa: E402

ROOT = Path(sys.argv[1]) / "notes" / "framework"


def rewrap(text, width=120):
    """Greedy wrap of running text at the width, no word broken."""
    return "\n".join(textwrap.wrap(" ".join(text.split()), width=width, break_long_words=False,
                                   break_on_hyphens=False)) + "\n"


IF_ROW_OLD = ("| `file` | `op` (`new`, `save`, `load`, `delete`), `name`, `note`, `f_cal_hz`, `instruments` | "
              "Keeps the calibration files |")
IF_ROW_NEW = ("| `file` | `op` (`new`, `save`, `load`, `delete`, `clear`), `name`, `note`, `f_cal_hz`, `instruments` | "
              "Keeps the calibration files. `clear` removes `calibration/current.txt` first, refused with \"could not "
              "remove calibration/current.txt: \" and the reason when it cannot, changing nothing, then puts an empty "
              "calibration in force as `new` does, the calibration frequency kept, and replies \"no calibration in "
              "force\": no calibration, also at the next start (plan Section 29.10) |")

IF_PANEL_OLD = (
    "`unsaved` or a file field is typed and not saved, asks before New, Load and a curve's × (titled \"Remove input n's\n"
    "curve\") only then, says in Delete's question that the file is removed, disables Load and Delete without files, and shows\n"
    "\"Made with: <input>, <output>, 48 kHz\" from `devices`. A table without a stream says \"No input stream.\" or \"No output\n"
    "stream.\". The import option reads \"Sound pressure (dB SPL)\".\n")
IF_PANEL_NEW_TEXT = (
    "`unsaved` or a file field is typed and not saved, asks before New, No calibration, Load and a curve's × (titled "
    "\"Remove input n's curve\") only then, says in Delete's question that the file is removed, disables Load and Delete "
    "without files, and shows \"Made with: <input>, <output>, 48 kHz\" from `devices`. A table without a stream says "
    "\"No input stream.\" or \"No output stream.\". The import option reads \"Sound pressure (dB SPL)\".")

CF_41_OLD_START = "The files are `calibration/NAME.json` in the data folder. The file `calibration/current.txt` holds the name of the\n"
CF_41_NEW_TEXT = (
    "The files are `calibration/NAME.json` in the data folder. The file `calibration/current.txt` holds the name of the "
    "file in force, written by Save and by Load and removed by No calibration. At start the gateway reads that name, "
    "trims white space from both ends, and loads the file (`load_current_file`); when `current.txt` is missing, names "
    "no valid file, or names a file that is missing or does not read, the gateway starts with a new, empty calibration "
    "without a message. The page lists the folder's `.json` files whose `format` is `scm-calibration-1` "
    "(`list_cal_files`), by file name.")
CF_PAGE_OLD = (
    "The page offers New, Save, Load and Delete (the `file` operation of `interfaces.md`, Section 22.4). Save writes the\n"
    "calibration in force under the name given or, when none is given, under its `name` field (read on Load, normally the\n"
    "file's own name), and records that name in `current.txt`.\n")
CF_PAGE_NEW_TEXT = (
    "The page offers New, Save, Load, Delete and No calibration (the `file` operation of `interfaces.md`, Section "
    "22.4). Save writes the calibration in force under the name given or, when none is given, under its `name` field "
    "(read on Load, normally the file's own name), and records that name in `current.txt`. New puts an empty "
    "calibration in force and leaves `current.txt`, so that the next start loads the file last saved or loaded; No "
    "calibration removes `current.txt` first and then puts an empty calibration in force, so that the next start "
    "begins with none too (`framework_plan.md`, Section 29.10).")

PF_ROW_OLD = ("| `calibration` | Text: a calibration's name, without `.json` | The Calibration page's calibration in force, "
              "as its Load does | `calibration/NAME.json` in the data folder |")
PF_ROW_NEW = ("| `calibration` | Text: a calibration's name, without `.json`, or empty | The Calibration page's calibration "
              "in force, as its Load does; an empty text puts none in force, as its No calibration does, and the report "
              "says \"Paths: no calibration\" (framework_plan.md, Section 29.10) | `calibration/NAME.json` in the data "
              "folder |")
PF_53_OLD = "  dots, hyphens and underscores, neither the first nor the last a space or a dot.\n"
PF_53_NEW = ("  dots, hyphens and underscores, neither the first nor the last a space or a dot. An empty `calibration` is not\n"
             "  a name but no calibration (Table 3).\n")


def cf_41_old(text):
    """The paragraph of Section 4.1 that begins with the files' place, up to its end (the blank line)."""
    a = text.find(CF_41_OLD_START)
    if a < 0 or text.count(CF_41_OLD_START) != 1:
        return None
    b = text.find("\n\n", a)
    return text[a:b + 1]


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    n = 0
    for old, new in pairs:
        if old is None:
            raise SystemExit(f"{rel}: an anchor paragraph was not found")
        if new in text:
            continue
        if text.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {text.count(old)} times: {old[:70]!r}")
        text = text.replace(old, new)
        n += 1
    return p, crlf, text, n


def main():
    out = []
    plan = ROOT / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    n = 0
    if "\n### 29.10 " not in text:
        m = re.search(r"^## 30\. ", text, re.M)
        if not m or not re.search(r"^### 29\.9 ", text, re.M):
            raise SystemExit("Section 29.9 or Section 30 is not in the plan")
        body = render((HERE / "section29_10.md").read_text(encoding="utf-8"))
        text = text[:m.start()].rstrip("\n") + "\n\n" + body + "\n" + text[m.start():]
        n = 1
    out.append((plan, crlf, text, n))

    out.append(edit("interfaces.md", [(IF_ROW_OLD, IF_ROW_NEW), (IF_PANEL_OLD, rewrap(IF_PANEL_NEW_TEXT))]))
    cf = (ROOT / "calibration_file_format.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    new41 = rewrap(CF_41_NEW_TEXT)
    out.append(edit("calibration_file_format.md",
                    [(cf_41_old(cf) if new41 not in cf else new41, new41), (CF_PAGE_OLD, rewrap(CF_PAGE_NEW_TEXT))]))
    out.append(edit("preset_file_format.md", [(PF_ROW_OLD, PF_ROW_NEW), (PF_53_OLD, PF_53_NEW)]))
    for p, crlf, text, n in out:
        if n:
            p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(f"{p.name}: {n} edit(s)")


if __name__ == "__main__":
    main()
