import sys, os, hashlib
import pymupdf

def info(path):
    d = pymupdf.open(path)
    h = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    ntext = sum(len(d[i].get_text()) for i in range(d.page_count))
    print(f'{path}\n  pages={d.page_count} sha256={h[:12]} textchars={ntext} meta={d.metadata}')

def render(path, outdir, a, b, dpi=160, prefix='p'):
    d = pymupdf.open(path)
    os.makedirs(outdir, exist_ok=True)
    for i in range(a - 1, min(b, d.page_count)):
        d[i].get_pixmap(dpi=dpi).save(os.path.join(outdir, f'{prefix}{i+1}.png'))
    print('rendered', a, 'to', min(b, d.page_count))

def find(path, *terms):
    d = pymupdf.open(path)
    for i in range(d.page_count):
        t = d[i].get_text().lower()
        hits = [x for x in terms if x.lower() in t]
        if hits:
            print(i + 1, hits)

def text(path, a, b):
    d = pymupdf.open(path)
    for i in range(a - 1, min(b, d.page_count)):
        print('=== page', i + 1)
        print(d[i].get_text())

def montage(path, outpng, pages, dpi=60, cols=4):
    from PIL import Image
    d = pymupdf.open(path)
    ims = []
    for p in pages:
        if 1 <= p <= d.page_count:
            pix = d[p - 1].get_pixmap(dpi=dpi)
            ims.append(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))
    w = max(i.width for i in ims); h = max(i.height for i in ims)
    rows = (len(ims) + cols - 1) // cols
    M = Image.new('RGB', (cols * w, rows * h), 'white')
    for k, im in enumerate(ims):
        M.paste(im, ((k % cols) * w, (k // cols) * h))
    M.save(outpng)
    print('montage', pages[0], '-', pages[-1], M.size)

def footers(path, outpng, pages, dpi=50, frac=0.10, cols=3):
    from PIL import Image, ImageDraw
    d = pymupdf.open(path)
    strips = []
    for p in pages:
        if 1 <= p <= d.page_count:
            pg = d[p - 1]
            r = pg.rect
            clip_b = pymupdf.Rect(r.x0, r.y1 - r.height * frac, r.x1, r.y1)
            clip_t = pymupdf.Rect(r.x0, r.y0, r.x1, r.y0 + r.height * frac)
            ims = []
            for clip in (clip_t, clip_b):
                pix = pg.get_pixmap(dpi=dpi, clip=clip)
                ims.append(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))
            w = max(i.width for i in ims); h = sum(i.height for i in ims)
            S = Image.new('RGB', (w + 60, h), 'white')
            S.paste(ims[0], (60, 0)); S.paste(ims[1], (60, ims[0].height))
            ImageDraw.Draw(S).text((2, h // 2 - 5), str(p), fill='red')
            strips.append(S)
    w = max(s.width for s in strips); h = max(s.height for s in strips)
    rows = (len(strips) + cols - 1) // cols
    M = Image.new('RGB', (cols * w, rows * h), 'white')
    for k, s in enumerate(strips):
        M.paste(s, ((k % cols) * w, (k // cols) * h))
    M.save(outpng)
    print('footers', pages[0], '-', pages[-1], M.size)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'footers':
        a, b = int(sys.argv[4]), int(sys.argv[5])
        step = int(sys.argv[6]) if len(sys.argv) > 6 else 1
        footers(sys.argv[2], sys.argv[3], list(range(a, b + 1, step)))
    if cmd == 'montage':
        a, b = int(sys.argv[4]), int(sys.argv[5])
        dpi = int(sys.argv[6]) if len(sys.argv) > 6 else 60
        cols = int(sys.argv[7]) if len(sys.argv) > 7 else 4
        montage(sys.argv[2], sys.argv[3], list(range(a, b + 1)), dpi, cols)
    if cmd == 'info':
        for p in sys.argv[2:]:
            info(p)
    elif cmd == 'render':
        dpi = int(sys.argv[6]) if len(sys.argv) > 6 else 160
        prefix = sys.argv[7] if len(sys.argv) > 7 else 'p'
        render(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), dpi, prefix)
    elif cmd == 'find':
        find(sys.argv[2], *sys.argv[3:])
    elif cmd == 'text':
        text(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
