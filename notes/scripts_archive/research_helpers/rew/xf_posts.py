"""Extract posts from a saved XenForo thread page.

Usage:
    python -I xf_posts.py <page.html> [--author NAME] [--max N] [--grep REGEX]

Prints, for each post: post id, author, datetime, then the post text
(bbWrapper content converted to plain text). Output is UTF-8.
"""
import html
import re
import sys


def to_text(fragment):
    s = re.sub(r'(?is)<script.*?</script>', '', fragment)
    s = re.sub(r'(?is)<style.*?</style>', '', s)
    s = re.sub(r'(?is)<br\s*/?>', '\n', s)
    s = re.sub(r'(?is)</p>|</div>|</li>|</blockquote>', '\n', s)
    s = re.sub(r'(?is)<li[^>]*>', '\n* ', s)
    s = re.sub(r'(?is)<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>',
               lambda m: f'{m.group(2)} [{m.group(1)}]', s)
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s)
    s = re.sub(r'[ \t\r\f\v]+', ' ', s)
    s = re.sub(r'\n\s*\n+', '\n', s)
    return s.strip()


def main():
    args = sys.argv[1:]
    author = None
    maxn = None
    grep = None
    if '--author' in args:
        i = args.index('--author'); author = args[i + 1]; del args[i:i + 2]
    if '--max' in args:
        i = args.index('--max'); maxn = int(args[i + 1]); del args[i:i + 2]
    if '--grep' in args:
        i = args.index('--grep'); grep = re.compile(args[i + 1], re.I); del args[i:i + 2]
    raw = open(args[0], 'rb').read().decode('utf-8', errors='replace')
    sys.stdout.reconfigure(encoding='utf-8')
    # Split on article.message blocks
    parts = re.split(r'(?is)(<article class="message[^"]*"[^>]*>)', raw)
    count = 0
    for k in range(1, len(parts), 2):
        head = parts[k]
        body = parts[k + 1] if k + 1 < len(parts) else ''
        a = re.search(r'data-author="([^"]*)"', head)
        pid = re.search(r'data-content="([^"]*)"', head)
        auth = html.unescape(a.group(1)) if a else '?'
        if author and auth != author:
            continue
        dt = re.search(r'<time[^>]*datetime="([^"]+)"', body)
        bb = re.search(r'(?is)<div class="bbWrapper">(.*?)</div>\s*<div class="js-selectToQuoteEnd">', body)
        if not bb:
            bb = re.search(r'(?is)<div class="bbWrapper">(.*?)</article>', body)
        text = to_text(bb.group(1)) if bb else ''
        if grep and not grep.search(text):
            continue
        print('=' * 80)
        print(f'POST {pid.group(1) if pid else "?"} | {auth} | {dt.group(1) if dt else "?"}')
        print(text)
        count += 1
        if maxn and count >= maxn:
            break


if __name__ == '__main__':
    main()
