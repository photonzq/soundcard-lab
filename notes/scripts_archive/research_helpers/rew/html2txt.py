"""Convert a saved HTML page to plain text (and optionally list links).

Usage:
    python -I html2txt.py <input.html> [--links] [--out <output.txt>]

Writes UTF-8 text to stdout or to --out.
"""
import html
import re
import sys


def convert(path, want_links=False):
    raw = open(path, 'rb').read()
    t = raw.decode('utf-8', errors='replace')
    t = re.sub(r'(?is)<script.*?</script>', '', t)
    t = re.sub(r'(?is)<style.*?</style>', '', t)
    out = []
    if want_links:
        for h, x in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t):
            x = re.sub(r'<[^>]+>', '', x).strip()
            out.append(f'{h} | {html.unescape(x)[:100]}')
        out.append('=====TEXT=====')
    s = re.sub(r'(?is)<br\s*/?>', '\n', t)
    s = re.sub(r'(?is)</p>|</div>|</li>|</h\d>|</tr>|</td>|</th>|</dt>|</dd>', '\n', s)
    s = re.sub(r'(?is)<li[^>]*>', '\n* ', s)
    s = re.sub(r'(?is)<h(\d)[^>]*>', lambda m: '\n' + '#' * int(m.group(1)) + ' ', s)
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s)
    s = re.sub(r'[ \t\r\f\v]+', ' ', s)
    s = re.sub(r'\n\s*\n+', '\n', s)
    out.append(s)
    return '\n'.join(out)


def main():
    args = sys.argv[1:]
    want_links = '--links' in args
    outpath = None
    if '--out' in args:
        i = args.index('--out')
        outpath = args[i + 1]
        del args[i:i + 2]
    args = [a for a in args if a != '--links']
    text = convert(args[0], want_links)
    if outpath:
        with open(outpath, 'w', encoding='utf-8') as f:
            f.write(text)
    else:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
