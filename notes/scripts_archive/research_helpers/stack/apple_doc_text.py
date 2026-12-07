"""Print readable text from Apple developer documentation JSON (DocC render JSON).

Usage: python -I apple_doc_text.py <file.json> [...]
Walks abstract/primaryContentSections/discussion and prints inline text,
code listings and declarations. Standard library only.
"""
import json
import sys


def inline(nodes):
    out = []
    for n in nodes or []:
        t = n.get("type")
        if t == "text":
            out.append(n.get("text", ""))
        elif t == "codeVoice":
            out.append(n.get("code", ""))
        elif t in ("emphasis", "strong", "newTerm"):
            out.append(inline(n.get("inlineContent")))
        elif t == "reference":
            out.append(n.get("identifier", "").split("/")[-1])
        elif t == "link":
            out.append(n.get("title", ""))
        else:
            out.append(inline(n.get("inlineContent")))
    return "".join(out)


def blocks(nodes, depth=0):
    for b in nodes or []:
        t = b.get("type")
        if t == "paragraph":
            print("  " * depth + inline(b.get("inlineContent")))
        elif t == "heading":
            print("  " * depth + "## " + b.get("text", ""))
        elif t == "codeListing":
            print("  " * depth + "[code] " + " | ".join(b.get("code", [])))
        elif t in ("unorderedList", "orderedList"):
            for it in b.get("items", []):
                blocks(it.get("content"), depth + 1)
        elif t == "aside":
            print("  " * depth + "[" + b.get("style", "note") + "]")
            blocks(b.get("content"), depth + 1)
        elif t == "termList":
            for it in b.get("items", []):
                print("  " * depth + "- " + inline(it.get("term", {}).get("inlineContent")))
                blocks(it.get("definition", {}).get("content"), depth + 1)
        else:
            blocks(b.get("content"), depth)


for path in sys.argv[1:]:
    d = json.load(open(path, encoding="utf-8"))
    md = d.get("metadata", {})
    print("=====", path, "|", md.get("title"), "|", md.get("roleHeading"),
          "| platforms:", [(p.get("name"), p.get("introducedAt"), p.get("deprecated")) for p in md.get("platforms", [])])
    print("abstract:", inline(d.get("abstract")))
    for sec in d.get("primaryContentSections", []):
        kind = sec.get("kind")
        if kind == "declarations":
            for dec in sec.get("declarations", []):
                print("[decl]", "".join(tok.get("text", "") for tok in dec.get("tokens", [])))
        elif kind == "parameters":
            for p in sec.get("parameters", []):
                print("[param]", p.get("name"), ":", " ".join(inline(c.get("inlineContent")) for c in p.get("content", [])))
        elif kind == "content":
            blocks(sec.get("content"))
        elif kind == "properties":
            for p in sec.get("items", []):
                print("[prop]", p.get("name"), ":", " ".join(inline(c.get("inlineContent")) for c in p.get("content", [])))
