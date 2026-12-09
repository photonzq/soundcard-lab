"""Usability review 4.7: the device lists and the folded Input and Output summaries carry the endpoint's full name as
a tooltip, since a narrow list cuts it off and endpoint names often differ only inside their brackets. Argument: the
frontend folder."""
import sys

root = sys.argv[1]
path = f"{root}/web/app.js"
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new):
    global s
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:70]!r}")
    s = s.replace(old, new)


rep('''    const used = list.find(d => d.in_use);
    if (used && document.activeElement !== select) select.value = used.id;
    return used || null;''',
    '''    const used = list.find(d => d.in_use);
    if (used && document.activeElement !== select) select.value = used.id;
    // the full endpoint name, which a narrow list cuts off and which often differs only in its brackets
    // (usability review 4.7)
    const shown = list.find(d => d.id === select.value);
    select.title = shown ? shown.name : "";
    return used || null;''')
rep('''+ " \\u2014 " + out.share_mode;''',
    '''+ " \\u2014 " + out.share_mode;
        $("out-summary").title = out.device;  // the full endpoint name (usability review 4.7)''')
rep('''        sum.className = "small";
    }''',
    '''        sum.className = "small";
    }
    sum.title = s.device;  // the full endpoint name (usability review 4.7)''')
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
