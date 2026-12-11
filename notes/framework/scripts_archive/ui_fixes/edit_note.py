"""Replaces texts in a markdown note and wraps each changed paragraph or list item again at 120 characters.

The edits are a JSON file: a list of [old, new] pairs, or ["after", anchor, paragraph] triples. Each old text (or anchor)
is matched with any run of white space between its words (so a line break in the note does not matter) and must occur
in exactly one paragraph, list item or table row, once; otherwise nothing is written. A table row stays one line; a list
item keeps its continuation indent. A triple inserts the paragraph, wrapped, after the block that holds the anchor, with
a blank line before it (a paragraph that starts with "| " is inserted as one table row, without the blank line). A
["literal", old, new] triple replaces old exactly, once in the note, and wraps nothing (for indented table rows and long
unwrapped lines). An ["after-item", anchor, item] triple inserts a list item ("- …" or "N. …"), wrapped with its
continuation indent, right after the list item that holds the anchor, without a blank line.

    python notes/framework/scripts_archive/ui_fixes/edit_note.py <note.md> <edits.json>
"""
import json
import re
import sys
import textwrap

ITEM = re.compile(r"^(\s*)(\d+\.|-)\s")


def block(lines, i):
    """The paragraph, list item or table row that starts at or holds line i: [start, end) and the continuation indent."""
    if lines[i].startswith("|"):
        return i, i + 1, ""
    s = i
    while s > 0 and lines[s - 1].strip() and not lines[s - 1].startswith(("#", "|")) and not ITEM.match(lines[s]):
        s -= 1
    e = i + 1
    while e < len(lines) and lines[e].strip() and not ITEM.match(lines[e]) and not lines[e].startswith(("#", "|")):
        e += 1
    m = ITEM.match(lines[s])
    return s, e, " " * len(m.group(0)) if m else ""


def main():
    note, edits = sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8"))
    with open(note, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    lines = src.split(eol)
    for edit in edits:
        if len(edit) == 3 and edit[0] == "literal":
            text = eol.join(lines)
            if text.count(edit[1]) != 1:
                sys.exit(f"not found once, nothing written: {edit[1][:70]}")
            lines = text.replace(edit[1], edit[2]).split(eol)
            continue
        after_item = len(edit) == 3 and edit[0] == "after-item"
        after = len(edit) == 3 and edit[0] in ("after", "after-item")
        old, new = (edit[1], edit[2]) if after else edit
        pat = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
        hits = []
        for i in range(len(lines)):
            if not lines[i].strip() or lines[i].startswith("#"):
                continue
            s, e, indent = block(lines, i)
            if s == i:
                joined = " ".join(l.strip() for l in lines[s:e])
                n = len(pat.findall(joined))
                if n:
                    hits.append((s, e, indent, joined, n))
        if len(hits) != 1 or hits[0][4] != 1:
            sys.exit(f"not found once, nothing written: {old[:70]}")
        s, e, indent, joined, _ = hits[0]
        if after_item:
            m = ITEM.match(new)
            if not m:
                sys.exit(f"not a list item: {new[:70]}")
            lines[e:e] = textwrap.wrap(new, width=120, subsequent_indent=" " * len(m.group(0)), break_long_words=False,
                                       break_on_hyphens=False)
            continue
        if after:
            if new.startswith("| "):
                lines[e:e] = [new]
            else:
                lines[e:e] = [""] + textwrap.wrap(new, width=120, break_long_words=False, break_on_hyphens=False)
            continue
        text = pat.sub(lambda m: new, joined)
        if lines[s].startswith("|"):
            lines[s:e] = [text]
        else:
            lines[s:e] = textwrap.wrap(text, width=120, subsequent_indent=indent, break_long_words=False,
                                       break_on_hyphens=False)
    with open(note, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))
    print(f"{len(edits)} edits written to {note}")


if __name__ == "__main__":
    main()
