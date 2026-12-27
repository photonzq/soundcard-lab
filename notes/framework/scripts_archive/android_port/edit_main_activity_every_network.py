"""Edits android/src/scm/app/MainActivity.java for the corrections of plan Section 159.42 (910c7442): a flag
everyNetwork, set when the gateway writes its line "on the network: ..." and cleared with the pages' links, which
pagesShown uses in place of the network spinner's choice. Each replacement must occur exactly once; the file's own line
endings are kept. Usage: python edit_main_activity_every_network.py <MainActivity.java>
"""
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
NL = "\r\n" if "\r\n" in s else "\n"
def rep(old, new, count=1):
    global s
    old = old.replace("\n", NL); new = new.replace("\n", NL)
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count} of {old!r}, found {n}")
    s = s.replace(old, new)
rep("    private final List<String> pageAddresses = new ArrayList<>();\n",
    "    private final List<String> pageAddresses = new ArrayList<>();\n"
    "    /** Whether the gateway said that it listens on every network (its line \"on the network: ...\"). */\n"
    "    private boolean everyNetwork;\n")
rep("        pageAddresses.clear();\n        announced = \"\";\n        startForegroundService",
    "        pageAddresses.clear();\n        everyNetwork = false;\n        announced = \"\";\n        startForegroundService")
rep("            pageAddresses.clear();\n            announced = \"\";\n        }\n",
    "            pageAddresses.clear();\n            everyNetwork = false;\n            announced = \"\";\n        }\n")
rep("                if (n.find()) {\n                    final Matcher u",
    "                if (n.find()) {\n                    everyNetwork = true;\n                    final Matcher u")
rep("        final Choice c = selected();\n        if (out.isEmpty() && !pageAddresses.isEmpty() && c != null && c.key.equals(\"any\")) {",
    "        if (out.isEmpty() && !pageAddresses.isEmpty() && everyNetwork) {")
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
