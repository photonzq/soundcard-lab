"""Restores the blank line before framework_plan.md's Section 64, which albrecht_docs_tables.py dropped (it joined
Section 63.8's last paragraph with the blank line after it); re-wraps interfaces.md's list of the windows' noise
bandwidths and page_logic_check.js's expected spectrum window list to 120 characters; adds the scripts_archive rows
of albrecht_docs_tables.py and of this script. Each change must match exactly once, or nothing is written. Run from the
repository root."""
import sys
from pathlib import Path

ROOT = Path.cwd()
NL = "\r\n"
FILES = {
    "plan": ROOT / "notes" / "framework" / "framework_plan.md",
    "interfaces": ROOT / "notes" / "framework" / "interfaces.md",
    "page_logic": ROOT / "frontend" / "checks" / "page_logic_check.js",
    "archive": ROOT / "notes" / "framework" / "scripts_archive" / "README.md",
}
PLAN_OLD = "is in `research_records/floor_flicker/albrecht_check_output.txt`." + NL + "## 64. "
PLAN_NEW = "is in `research_records/floor_flicker/albrecht_check_output.txt`." + NL + NL + "## 64. "
IF_OLD = ("HFT90D 3.883, Flat top, HFT116D 4.219, Flat top, HFT144D 4.539, Albrecht minimum sidelobe, 7 terms 2.630 "
          "(`FftDialog.ENBW_BINS`, which keeps them to 16 digits," + NL +
          "from framework_plan.md, Eq. (249)). The example's ENBW is $4.5386 \\times 48000/8192 = 4.5386 \\times 5.8594 "
          "= 26.59$ Hz." + NL)
IF_NEW = ("HFT90D 3.883, Flat top, HFT116D 4.219, Flat top, HFT144D 4.539, Albrecht minimum sidelobe, 7 terms 2.630" + NL +
          "(`FftDialog.ENBW_BINS`, which keeps them to 16 digits, from framework_plan.md, Eq. (249)). The example's ENBW is"
          + NL + "$4.5386 \\times 48000/8192 = 4.5386 \\times 5.8594 = 26.59$ Hz." + NL)
JS_OLD = ('          specWindows === "hft144d, hft116d, hft90d, flattop, blackmanharris7, albrecht7, blackmanharris, hann, '
          'rect" ? 1 : 0, 1, 0);' + NL)
JS_NEW = ('          specWindows === "hft144d, hft116d, hft90d, flattop, blackmanharris7, albrecht7, blackmanharris, hann, '
          'rect"' + NL + "              ? 1 : 0, 1, 0);" + NL)
ROW_AFTER = ("| `floor_flicker/albrecht_docs.py` | Section 63.8 with the derivation, the 7-term passages of Sections 63.4 to "
             "63.7 and Tables 123 and 124, the references [A13] and [A16], `interfaces.md`'s window code 8, the code "
             "comments' page for Albrecht's zeros, and these rows. | Historical |" + NL)
ROWS_NEW = (
    "| `floor_flicker/albrecht_docs_tables.py` | Section 63.8 and Table 124's row on Albrecht's window: his Tables 1 "
    "and 2 named as [A13]'s, so that they are not read as the plan's own tables, and the paragraphs re-wrapped. It "
    "dropped the blank line before Section 64, which `albrecht_docs_fix.py` restores. | Historical |" + NL +
    "| `floor_flicker/albrecht_docs_fix.py` | Restores the blank line before Section 64; re-wraps `interfaces.md`'s list "
    "of the windows' noise bandwidths and `page_logic_check.js`'s expected spectrum window list to 120 characters; adds "
    "these two rows. | Historical |" + NL)
EDITS = [("plan", PLAN_OLD, PLAN_NEW), ("interfaces", IF_OLD, IF_NEW), ("page_logic", JS_OLD, JS_NEW),
         ("archive", ROW_AFTER, ROW_AFTER + ROWS_NEW)]


def main():
    texts = {k: p.read_bytes().decode("utf-8") for k, p in FILES.items()}
    for key, old, new in EDITS:
        n = texts[key].count(old)
        if n != 1:
            sys.exit(f"{key}: the text to change found {n} times, expected 1; nothing written")
        texts[key] = texts[key].replace(old, new)
    for key, old, new in EDITS:
        longest = max(len(l) for l in new.split(NL) if not l.startswith("|"))
        print(f"{key}: changed; longest new line outside a table {longest} characters")
    for key, p in FILES.items():
        p.write_bytes(texts[key].encode("utf-8"))


if __name__ == "__main__":
    main()
