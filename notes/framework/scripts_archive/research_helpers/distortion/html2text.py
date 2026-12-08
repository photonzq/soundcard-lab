import sys, re, html
path = sys.argv[1]
start = sys.argv[2] if len(sys.argv) > 2 else None
n = int(sys.argv[3]) if len(sys.argv) > 3 else 12000
t = open(path, encoding='utf-8', errors='replace').read()
t = re.sub(r'(?is)<script.*?</script>|<style.*?</style>', '', t)
t = re.sub(r'(?i)<br\s*/?>|</p>|</h\d>|</li>|</tr>', '\n', t)
t = re.sub(r'<[^>]+>', ' ', t)
t = html.unescape(t)
t = re.sub(r'[ \t\r\f\v]+', ' ', t)
t = re.sub(r'\n\s*\n+', '\n', t)
i = t.find(start) if start else 0
if i < 0:
    i = 0
sys.stdout.reconfigure(encoding='utf-8')
print(t[i:i + n])
