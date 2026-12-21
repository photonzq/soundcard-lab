"""The span-safe wrapping of the plan's paragraphs for the decay views' notes (the function of
notes_decay_design.py, kept here so that later scripts import it without running that one)."""


def wrap_md(text, width=120):
    """Wraps each paragraph and list item at `width` columns without breaking an inline $...$ span; tables, display
    equations ($$ blocks), figures and headings stay as written."""
    out = []
    for block in text.split("\n\n"):
        first = block.lstrip("\n")
        if not first or first.startswith(("|", "$$", "![", "#")) or "\n$$" in block:
            out.append(block)
            continue
        items, cur = [], None
        for line in block.split("\n"):
            st = line.strip()
            if not st:
                continue  # a blank line inside a block (its end) adds no word
            if st.startswith("- ") or (st[:1].isdigit() and ". " in st[:4]):
                cur = [st]
                items.append(cur)
            elif cur is None:
                cur = [st]
                items.append(cur)
            else:
                cur.append(st)
        lines = []
        for it in items:
            words = " ".join(it).split(" ")
            toks, acc, inside = [], [], False
            for w in words:
                acc.append(w)
                inside ^= (w.count("$") % 2 == 1)
                if not inside:
                    toks.append(" ".join(acc))
                    acc = []
            if acc:
                toks.append(" ".join(acc))
            lead = toks[0].split(" ")[0] if toks else ""
            indent = " " * (len(lead) + 1) if (lead == "-" or (lead[:-1].isdigit() and lead.endswith("."))) else ""
            line = ""
            for t in toks:
                if line and len(line) + 1 + len(t) > width:
                    lines.append(line)
                    line = indent + t
                else:
                    line = t if not line else line + " " + t
            lines.append(line)
        out.append("\n".join(lines))
    return "\n\n".join(out)
