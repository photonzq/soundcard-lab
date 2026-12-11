"""Rewrites the FRA warnings recorded in the frozen reference data gateway/checks/data/gen_messages.json in the wording
of the FRA page's note (ui_audit.md, GEN-23 and SWP-21; interfaces.md, Section 8.5).

The recorded form "Other sources are active on the driven output (output 1: tone 1, source 3; output 2: tone 3). The
response contains them: check the Generator page." becomes "Output 1 also plays the tone generator and Source 3; output
2 also plays Tone 3: the response contains them." by the rules of gen_shared_sentence (gateway/src/generator.cpp):
outputs that carry the same signals share one clause, the signals go by the Generator page's names for its rows ("tone
1" the tone generator, "tone n" Tone n, sources 7 and 8, the inputs' pass-through slots, input 1 and input 2, "source
n" Source n), and "them" stands for more than one signal. Each recorded text is replaced where it stands in the file,
so that the rest of the file keeps its bytes. Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/shared_sentence_ref.py
"""
import re
import sys

PATH = "gateway/checks/data/gen_messages.json"
OLD = re.compile(r"Other sources are active on the driven output \(([^()]*)\)\. The response contains them: check the "
                 r"Generator page\.")
INPUT_SLOT0 = 6  # the first input row's source slot, 0-based (generator.h, kGenInputSlot0)
INPUT_ROWS = 2


def label(name):
    kind, n = name.split(" ")
    n = int(n)
    if kind == "tone":
        return "the tone generator" if n == 1 else f"Tone {n}"
    c = n - 1 - INPUT_SLOT0
    return f"input {c + 1}" if 0 <= c < INPUT_ROWS else f"Source {n}"


def listed(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def sentence(where):
    shared = []
    for part in where.split("; "):
        out, names = part.split(": ", 1)
        shared.append((int(out.split(" ")[1]), names.split(", ")))
    shared.sort(key=lambda e: e[0])
    groups, distinct = [], []
    for out, names in shared:
        for n in names:
            if n not in distinct:
                distinct.append(n)
        for g in groups:
            if g[1] == names:
                g[0].append(out)
                break
        else:
            groups.append([[out], names])
    clauses = []
    for i, (outs, names) in enumerate(groups):
        several = len(outs) > 1
        clauses.append(("o" if i else "O") + "utput" + ("s " if several else " ") + listed([str(o) for o in outs]) +
                       (" also play " if several else " also plays ") + listed([label(n) for n in names]))
    return "; ".join(clauses) + ": the response contains " + ("them." if len(distinct) > 1 else "it.")


def main():
    text = open(PATH, encoding="utf-8", newline="").read()
    found = sorted(set(m.group(0) for m in OLD.finditer(text)))
    for old in found:
        new = sentence(OLD.fullmatch(old).group(1))
        print(f"{text.count(old):3d} x {new}")
        text = text.replace(old, new)
    if "Other sources are active" in text:
        sys.exit("a recorded warning was not in the expected form; nothing written")
    open(PATH, "w", encoding="utf-8", newline="").write(text)
    print(f"{len(found)} texts rewritten in {PATH}")


if __name__ == "__main__":
    main()
