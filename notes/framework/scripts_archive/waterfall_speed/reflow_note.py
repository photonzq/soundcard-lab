"""Re-wraps the paragraphs of a markdown note that hold a line over the limit (120 characters unless given), keeping
$...$ and `...` spans whole; table rows, headings, display math and image lines are left alone, and a list item keeps
its marker with its continuation lines indented under it. Used on plan Section 150's text (section150.md); compare the
words before and after, as was done there.

    python reflow_note.py FILE [WIDTH]
"""
import re, sys
path = sys.argv[1]; width = int(sys.argv[2]) if len(sys.argv) > 2 else 120
lines = open(path, encoding='utf-8').read().split('\n')
def skip(l):
    return l.startswith('|') or l.startswith('#') or l.startswith('$$') or l.startswith('![') or not l.strip()
def wrap(words, first, rest):
    res, cur = [], first
    base = len(first)
    for w in words:
        if len(cur) > len(first if not res else rest) and len(cur) + 1 + len(w) > width:
            res.append(cur); cur = rest + w
        else:
            cur = cur + (' ' if len(cur) > len(first if not res else rest) else '') + w
    res.append(cur)
    return res
out, i = [], 0
while i < len(lines):
    l = lines[i]
    if skip(l):
        out.append(l); i += 1; continue
    j = i + 1
    m = re.match(r'^(\s*)([-*] |\d+\. )?', l)
    lead = m.group(1) + (m.group(2) or '')
    cont = ' ' * len(lead)
    while (j < len(lines) and not skip(lines[j]) and lines[j].startswith(cont)
           and not re.match(r'^\s*([-*] |\d+\. )', lines[j])):
        j += 1
    block = lines[i:j]
    if max(len(x) for x in block) > width:
        text = ' '.join(x.strip() for x in block)
        body = text[len(lead.strip()):].strip() if m.group(2) else text
        guarded = re.sub(r'\$[^$]+\$|`[^`]+`', lambda mm: mm.group(0).replace(' ', '\x00'), body)
        words = [w.replace('\x00', ' ') for w in guarded.split()]
        out.extend(wrap(words, lead, cont))
    else:
        out.extend(block)
    i = j
open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
