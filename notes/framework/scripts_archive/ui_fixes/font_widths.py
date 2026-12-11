"""Advance widths of the text the ten pages show at first, in Selawik against the Windows fonts (ui_audit.md, "A
fallback for the Windows fonts", and the user's decision 3): the whole-text ratio and the spread over the labels at
weights 400, 600 and 700, the digits, the vertical metrics, and Selawik's character map against the characters the
pages use. The reference is Segoe UI Variable at optical size 14 (what Chrome on Windows 11 draws at 14 px, with
`font-optical-sizing: auto`), with tabular figures as `body` asks for (`font-variant-numeric: tabular-nums`); Segoe UI
(Windows 10) is measured beside it. Widths are sums of advance widths, without kerning, as the audit measured, and a
second time with the reference fonts' GPOS pair kerning (Selawik has none), which is closer to what a browser draws.

Arguments: the folder `frontend/web` and the folder holding the Selawik 1.01 release fonts `selawk.ttf`,
`selawksb.ttf` and `selawkb.ttf` (github.com/microsoft/Selawik, release 1.01). `--fonts` names the Windows fonts
folder (default C:\\Windows\\Fonts). Prints the tables; writes nothing.

    python font_widths.py <repo>/frontend/web <folder with the Selawik TTFs>
"""
import argparse
import html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.varLib.models import normalizeLocation, piecewiseLinearMap
from fontTools.varLib.varStore import VarStoreInstancer

PAGES = ("index", "generator", "lockin", "fra", "sweeps", "impedance", "meters", "files", "filters", "calibration")
SKIP = {"script", "style", "template", "head", "math"}
ASCII_SPACE = " \t\n\r\f"  # what CSS collapses; a no-break, thin or em space is a character of the text
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


def private_use(ch):
    return 0xE000 <= ord(ch) <= 0xF8FF


class PageText(HTMLParser):
    """Text nodes of a page, whitespace collapsed. Each node is tagged with whether it is shown when the page opens:
    not inside a closed information bubble (`popover`), a `hidden` element or a closed `dialog`. MathML and private-use
    characters (the icon glyphs) are left out of the text and counted on their own."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []  # (tag, skipped, not shown at first, inside MathML)
        self.nodes = []  # (text, shown at first)
        self.all_chars = set()
        self.math_chars = set()
        self.icon_chars = set()

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        a = dict(attrs)
        _, skip, unshown, in_math = self.stack[-1] if self.stack else ("", False, False, False)
        self.stack.append((tag, skip or tag in SKIP,
                           unshown or "popover" in a or "hidden" in a or (tag == "dialog" and "open" not in a),
                           in_math or tag == "math"))

    def handle_endtag(self, tag):
        # close up to the matching tag (the pages are well formed; this only guards against a stray end tag)
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if not self.stack:
            return
        if self.stack[-1][3]:
            self.math_chars.update(ch for ch in data if ch not in ASCII_SPACE)
            return
        if self.stack[-1][1]:
            return
        text = re.sub(r"[ \t\n\r\f]+", " ", data).strip(ASCII_SPACE)
        if not text:
            return
        self.icon_chars.update(ch for ch in text if private_use(ch))
        text = "".join(ch for ch in text if not private_use(ch)).strip(ASCII_SPACE)
        if not text:
            return
        self.all_chars.update(text)
        self.nodes.append((text, not self.stack[-1][2]))


def read_pages(web):
    nodes, chars, math, icons = [], set(), set(), set()
    for p in PAGES:
        parser = PageText()
        parser.feed((web / f"{p}.html").read_text(encoding="utf-8"))
        nodes += parser.nodes
        chars |= parser.all_chars
        math |= parser.math_chars
        icons |= parser.icon_chars
    # Text the scripts write at run time: every non-ASCII character of the scripts, written out or as a \u escape or
    # an HTML entity (all printable ASCII is in every font measured here), the icon glyphs counted on their own.
    js_chars = set()
    for js in sorted(web.glob("*.js")):
        src = js.read_text(encoding="utf-8")
        for m in re.finditer(r"\\u\{?([0-9A-Fa-f]{4,5})\}?", src):
            js_chars.add(chr(int(m.group(1), 16)))
        for m in re.finditer(r"&(#x[0-9A-Fa-f]+|#[0-9]+|[A-Za-z][A-Za-z0-9]*);", src):  # entities in markup strings
            ch = html.unescape(m.group(0))
            if len(ch) == 1:
                js_chars.add(ch)
        js_chars.update(ch for ch in src if ord(ch) > 0x7E)
    icons |= {ch for ch in js_chars if private_use(ch)}
    js_chars = {ch for ch in js_chars if not private_use(ch) and ch not in ASCII_SPACE}
    return nodes, chars, js_chars, math, icons


class Widths:
    """Advance widths of one static font in font units, with the `tnum` substitution and optional GPOS pair kerning.
    `deltas` resolves the kerning's variation indices of a variable font at the instance's location."""

    def __init__(self, loaded, tnum=True):
        font, self.deltas = loaded
        self.font = font
        self.upem = font["head"].unitsPerEm
        self.cmap = font.getBestCmap()
        self.hmtx = font["hmtx"]
        self.tnum = self._single_subst("tnum") if tnum else {}
        self.kern_lookups = self._kern_lookups()
        self._pairs = {}

    def _feature_lookups(self, table, tag):
        if table not in self.font:
            return []
        t = self.font[table].table
        idx = set()
        for sr in t.ScriptList.ScriptRecord:
            if sr.ScriptTag in ("latn", "DFLT") and sr.Script.DefaultLangSys is not None:
                idx.update(sr.Script.DefaultLangSys.FeatureIndex)
        lookups = set()
        for i in idx:
            fr = t.FeatureList.FeatureRecord[i]
            if fr.FeatureTag == tag:
                lookups.update(fr.Feature.LookupListIndex)
        return [t.LookupList.Lookup[i] for i in sorted(lookups)]

    def _single_subst(self, tag):
        mapping = {}
        for lk in self._feature_lookups("GSUB", tag):
            for st in lk.SubTable:
                if lk.LookupType == 7:
                    st = st.ExtSubTable
                if getattr(st, "LookupType", lk.LookupType) == 1:
                    mapping.update(st.mapping)
        return mapping

    def _kern_lookups(self):
        out = []
        for lk in self._feature_lookups("GPOS", "kern"):
            subs = []
            for st in lk.SubTable:
                if lk.LookupType == 9:
                    st = st.ExtSubTable
                if getattr(st, "LookupType", lk.LookupType) == 2:
                    subs.append((st, {g: i for i, g in enumerate(st.Coverage.glyphs)}))
            if subs:
                out.append(subs)
        return out

    def _xadv(self, rec, name):
        v = getattr(rec, name, None)
        if v is None:
            return 0
        x = getattr(v, "XAdvance", 0) or 0
        dev = getattr(v, "XAdvDevice", None)
        if dev is not None and dev.DeltaFormat == 0x8000 and self.deltas is not None:
            x += self.deltas((dev.StartSize << 16) + dev.EndSize)
        return x

    def _pair(self, g1, g2):
        """The pair's kerning: in each lookup of the `kern` feature the first subtable that matches applies."""
        key = (g1, g2)
        if key in self._pairs:
            return self._pairs[key]
        total = 0
        for subs in self.kern_lookups:
            for st, cov in subs:
                if g1 not in cov:
                    continue
                if st.Format == 1:
                    ps = st.PairSet[cov[g1]]
                    hit = next((r for r in ps.PairValueRecord if r.SecondGlyph == g2), None)
                    if hit is None:
                        continue
                    total += self._xadv(hit, "Value1") + self._xadv(hit, "Value2")
                    break
                c1 = st.ClassDef1.classDefs.get(g1, 0)
                c2 = st.ClassDef2.classDefs.get(g2, 0)
                rec = st.Class1Record[c1].Class2Record[c2]
                total += self._xadv(rec, "Value1") + self._xadv(rec, "Value2")
                break
        self._pairs[key] = total
        return total

    def has(self, ch):
        return ord(ch) in self.cmap

    def glyph(self, ch):
        g = self.cmap[ord(ch)]
        return self.tnum.get(g, g)

    def width(self, text, kern=False):
        """Width in em of the characters the font holds."""
        gs = [self.glyph(ch) for ch in text if self.has(ch)]
        w = sum(self.hmtx[g][0] for g in gs)
        if kern and self.kern_lookups:
            w += sum(self._pair(a, b) for a, b in zip(gs, gs[1:]))
        return w / self.upem


_FONTS = {}
MISSING_VARIDX = set()


def static_font(path, axes=None):
    """The font and a resolver of its kerning's variation deltas, at `axes` if it is variable. The advances come
    from the font instanced by fontTools with its GDEF removed (HVAR applied); fontTools 4.60 fails on Segoe UI
    Variable's GPOS (a variation index outside the store) both when instancing and when subsetting, so the kerning
    is read from the variable GPOS and its deltas resolved here from GDEF's store, an index outside the store
    counting as no delta (as HarfBuzz does). Cached."""
    key = (str(path), tuple(sorted(axes.items())) if axes else None)
    if key in _FONTS:
        return _FONTS[key]
    if not axes:
        _FONTS[key] = (TTFont(path), None)
        return _FONTS[key]
    orig = TTFont(path)
    fvar = orig["fvar"]
    loc = normalizeLocation(axes, {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in fvar.axes})
    if "avar" in orig:
        loc = {t: piecewiseLinearMap(v, orig["avar"].segments.get(t, {-1: -1, 0: 0, 1: 1})) for t, v in loc.items()}
    vsi = VarStoreInstancer(orig["GDEF"].table.VarStore, fvar.axes, loc)

    def deltas(varidx):
        try:
            return round(vsi[varidx])
        except (KeyError, IndexError):
            MISSING_VARIDX.add(varidx)
            return 0

    f = TTFont(path)
    del f["GDEF"]
    inst = instancer.instantiateVariableFont(f, axes)
    inst["GPOS"] = orig["GPOS"]  # the variable GPOS, its deltas resolved by `deltas`
    _FONTS[key] = (inst, deltas)
    return _FONTS[key]


def pct(x):
    return f"{100 * x:+.2f} %"


def compare(name, ref, cand, labels, text, kern):
    common = "".join(ch for ch in text if ref.has(ch) and cand.has(ch))
    w_ref = ref.width(common, kern=kern)
    w_cand = cand.width(common, kern=kern)  # a font without kerning lookups is measured without
    ratio = w_cand / w_ref
    sa = 1 / ratio
    rl = []
    for lab in labels:
        lab = "".join(ch for ch in lab if ref.has(ch) and cand.has(ch))
        if len(lab) < 4:
            continue
        rl.append((cand.width(lab, kern=kern) / ref.width(lab, kern=kern), lab))
    rl.sort()
    rs = [r for r, _ in rl]
    p95 = rs[int(round(0.95 * (len(rs) - 1)))]
    wide = max(rs)
    narrow = min(rs)
    print(f"  {name:44s} ratio {ratio:.4f}  size-adjust {100 * sa:6.2f} %  labels {len(rs)}: "
          f"95th pct {pct(p95 - 1)}, max {pct(wide - 1)}, min {pct(narrow - 1)}; after size-adjust 95th pct "
          f"{pct(p95 * sa - 1)}, max {pct(wide * sa - 1)}")
    print(f"  {'':44s} widest label: \"{rl[-1][1][:60]}\"")
    return ratio, rs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("web", type=Path)
    ap.add_argument("selawik", type=Path)
    ap.add_argument("--fonts", type=Path, default=Path(r"C:\Windows\Fonts"))
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    nodes, html_chars, js_chars, math_chars, icon_chars = read_pages(a.web)
    shown = [t for t, s in nodes if s]
    text_shown = " ".join(shown)
    text_all = " ".join(t for t, _ in nodes)
    labels = sorted({t for t in shown if len(t) >= 4})
    print(f"Pages: {len(PAGES)}; text shown at first {len(text_shown)} characters in {len(shown)} text nodes, "
          f"{len(labels)} distinct labels of four or more characters; with hidden elements and closed bubbles "
          f"{len(text_all)} characters.")

    sel = {w: a.selawik / f for w, f in ((400, "selawk.ttf"), (600, "selawksb.ttf"), (700, "selawkb.ttf"))}
    seg = {400: a.fonts / "segoeui.ttf", 600: a.fonts / "seguisb.ttf", 700: a.fonts / "segoeuib.ttf"}
    var = a.fonts / "SegUIVar.ttf"

    print("\nWidths over the text shown at first (ratio = font / Segoe UI Variable at opsz 14, same weight; "
          "size-adjust = 1 / ratio):")
    results = {}
    for wt in (400, 600, 700):
        ref_t = Widths(static_font(var, {"wght": wt, "opsz": 14}), tnum=True)
        ref_p = Widths(static_font(var, {"wght": wt, "opsz": 14}), tnum=False)
        s_t = Widths(static_font(sel[wt]), tnum=True)
        g_t = Widths(static_font(seg[wt]), tnum=True)
        g_p = Widths(static_font(seg[wt]), tnum=False)
        print(f" weight {wt}, tabular figures (the page's rule), no kerning:")
        results[(wt, "plain")] = compare(f"Selawik {sel[wt].name}", ref_t, s_t, labels, text_shown, kern=False)
        compare(f"Segoe UI {seg[wt].name}", ref_t, g_t, labels, text_shown, kern=False)
        print(f" weight {wt}, tabular figures, the Segoe fonts' kerning applied (Selawik has none):")
        results[(wt, "kern")] = compare(f"Selawik {sel[wt].name}", ref_t, s_t, labels, text_shown, kern=True)
        compare(f"Segoe UI {seg[wt].name}", ref_t, g_t, labels, text_shown, kern=True)
        if wt == 400:
            print(" weight 400, default (proportional) figures, no kerning (the audit's table):")
            compare(f"Segoe UI {seg[wt].name}", ref_p, g_p, labels, text_shown, kern=False)
            ref_12 = Widths(static_font(var, {"wght": wt, "opsz": 12}), tnum=True)
            print(" weight 400, tabular figures, no kerning, Segoe UI Variable at opsz 12 (the small text):")
            compare(f"Selawik {sel[wt].name}", ref_12, s_t, labels, text_shown, kern=False)

    if MISSING_VARIDX:
        print(f"  ({len(MISSING_VARIDX)} kerning variation indices outside Segoe UI Variable's store, taken as no "
              f"delta: {', '.join(f'{v >> 16}/{v & 0xFFFF}' for v in sorted(MISSING_VARIDX)[:8])}...)")

    print("\nDigits (advance in font units of 2048; tnum = after the tabular-figures substitution):")
    for wt in (400, 600, 700):
        s = Widths(static_font(sel[wt]), tnum=True)
        rv = Widths(static_font(var, {"wght": wt, "opsz": 14}), tnum=True)
        rp = Widths(static_font(var, {"wght": wt, "opsz": 14}), tnum=False)
        g = Widths(static_font(seg[wt]), tnum=True)
        row = lambda w: " ".join(str(w.hmtx[w.glyph(d)][0]) for d in "0123456789")
        print(f"  {wt}: Selawik {row(s)}  (tnum lookup: {'yes' if s.tnum else 'none'})")
        print(f"       Segoe UI Variable tnum {row(rv)}; default {row(rp)}")
        print(f"       Segoe UI tnum {row(g)}")

    print("\nVertical metrics (font units of 2048):")
    for label, path in [("Selawik 400", sel[400]), ("Selawik 600", sel[600]), ("Selawik 700", sel[700]),
                        ("Segoe UI", seg[400]), ("Segoe UI Variable", var)]:
        f = TTFont(path, lazy=True)
        h, o = f["hhea"], f["OS/2"]
        print(f"  {label:18s} hhea {h.ascent}/{-h.descent}/{h.lineGap}  typo {o.sTypoAscender}/{-o.sTypoDescender}/"
              f"{o.sTypoLineGap}  win {o.usWinAscent}/{o.usWinDescent}  USE_TYPO_METRICS {(o.fsSelection >> 7) & 1}")

    print("\nCharacter map:")
    cm = {wt: TTFont(p, lazy=True).getBestCmap() for wt, p in sel.items()}
    same = cm[400].keys() == cm[600].keys() == cm[700].keys()
    print(f"  Selawik holds {len(cm[400])} code points; the three weights {'agree' if same else 'DIFFER'}.")
    seg_cm = set(TTFont(seg[400], lazy=True).getBestCmap()) & set(TTFont(var, lazy=True).getBestCmap())
    outside = sorted(set(cm[400]) - seg_cm)
    print(f"  Code points of Selawik's that Segoe UI or Segoe UI Variable lacks: "
          f"{' '.join(f'U+{c:04X}' for c in outside) or 'none'}")
    for name, cs in (("page text (HTML)", html_chars), ("scripts' strings, non-ASCII", js_chars),
                     ("MathML", math_chars)):
        miss = sorted(ch for ch in cs if ord(ch) not in cm[400])
        print(f"  {name}: {len(cs)} distinct characters, not in Selawik {len(miss)}: "
              + " ".join(f"U+{ord(ch):04X} {ch}" for ch in miss))
    print(f"  icon glyphs (private use): {' '.join(f'U+{ord(ch):04X}' for ch in sorted(icon_chars))}")
    ranges, cps = [], sorted(cm[400])
    start = prev = cps[0]
    for c in cps[1:] + [None]:
        if c is not None and c == prev + 1:
            prev = c
            continue
        ranges.append(f"U+{start:X}" if start == prev else f"U+{start:X}-{prev:X}")
        if c is not None:
            start = prev = c
    print(f"  unicode-range ({len(ranges)} ranges): {', '.join(ranges)}")


if __name__ == "__main__":
    main()
