"""Drawing helpers for the block diagrams of the sound-card measurement survey (Soundcard_measurement_apps).

This is a copy of the flow-diagram helper of the Rigol OOS notes (Rigol_OOS_watch/scripts_archive/flow_style.py)
with roles that describe audio software and drivers instead of scope gateware; the drawing and checking code is
unchanged.

A diagram is a grid of blocks joined by arrows. Blocks are placed by column and row (row 0 at the top) and may span
several cells. Every block has a role that sets its edge colour and a light fill, so that the same colour means the
same kind of hardware or software in every figure. An optional badge in the top-left corner states the figure's point
in one line. A legend row under the drawing lists the roles and line styles that the figure uses.

After drawing, `Diagram.check()` measures every text with the renderer and reports (1) text that does not fit its
block, (2) blocks that overlap, (3) arrow labels or other texts (with their white backgrounds) that overlap a block,
a label or each other, (4) lines that run through a block other than their own ends, or through a label or text
that is not their own, (5) two lines that run on top of each other, and (6) texts that leave the canvas. The figure
scripts call it before saving and stop on any problem, so that the visual check that follows only has to judge
readability and layout.

The images carry no equation, figure or section numbers: the same file can appear in two notes, and the notes'
numbers change; the captions give those references.

Style: Arial 8 pt everywhere, the palette of the plotting guide, white background, PNG at 600 dpi and PDF with
editable text (Type 42).
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E",
    "neutral": "#4D4D4D",
    "warm_accent": "#9E403D",
    "cool_accent": "#477A57",
    "purple_accent": "#6B5B95",
    "teal_accent": "#3F7F82",
    "brown_accent": "#7D5C46",
    "grey_accent": "#6F6F6F",
    "highlight": "#EED671",
    "annotation": "#767676",
    "text": "#272727",
    "axes": "#000000",
    "background": "#FFFFFF",
}


def _tint(hex_color, amount):
    """Mix a colour with white; amount = share of white."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (round(c + (255 - c) * amount) for c in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


# role -> (legend text, edge colour, fill colour, edge line style)
ROLES = {
    "program": ("Measurement program", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "api": ("Windows audio interface (user mode)", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "engine": ("Stage that can change the samples", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "kernel": ("Windows kernel-mode audio driver", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "vendor": ("Driver written by the sound-card maker", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86),
               "-"),
    "hw": ("Sound-card hardware", COLORS["neutral"], "#FFFFFF", "-"),
    "library": ("Library inside the program", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "analog": ("Detector or analog front end", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
}

# Layout presets, so that block sizes and spacing are the same in every note. "compact" is the grid of the earlier
# diagrams; "labelled" leaves room for a two-line interface label above every horizontal arrow and beside every
# vertical one (Diagram.iface), at the cost of four columns at most within the 7.2 in width.
PRESETS = {
    "compact": dict(cell_w=1.02, cell_h=0.74, gap_x=0.24, gap_y=0.40),
    "labelled": dict(cell_w=1.10, cell_h=0.74, gap_x=0.76, gap_y=0.56),
}

# verdict -> (edge colour, fill colour)
VERDICTS = {
    "good": (COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.80)),
    "limited": (COLORS["brown_accent"], _tint(COLORS["highlight"], 0.35)),
    "bad": (COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.80)),
    "open": (COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.82)),
}

LINES = {
    "data": ("Data or signal", COLORS["neutral"], "-"),
    "control": ("Control, reference or timing", COLORS["annotation"], (0, (5, 2))),
    "feedback": ("Feedback", COLORS["warm_accent"], "-"),
    "optional": ("Optional path", COLORS["annotation"], (0, (1.5, 1.5))),
}

LINE_SPACING = 1.25
PAD_IN = 0.06  # inner padding of a block, inches


def configure():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "text.color": COLORS["text"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "mathtext.fontset": "cm", "text.usetex": False, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white",
    })


class Block:
    def __init__(self, diagram, key, x, y, w, h, title, lines, role):
        self.d, self.key = diagram, key
        self.x, self.y, self.w, self.h = x, y, w, h  # x, y = lower-left corner, inches
        self.title, self.lines, self.role = title, lines, role
        self.texts = []

    def side(self, s, frac=0.5):
        """Point on a side: 'l', 'r', 't', 'b'; frac runs left->right or bottom->top."""
        if s == "l":
            return (self.x, self.y + frac * self.h)
        if s == "r":
            return (self.x + self.w, self.y + frac * self.h)
        if s == "t":
            return (self.x + frac * self.w, self.y + self.h)
        if s == "b":
            return (self.x + frac * self.w, self.y)
        raise ValueError(s)

    @property
    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)


class Diagram:
    """Grid diagram. cols x rows cells of cell_w x cell_h inches with gaps gap_x, gap_y."""

    def __init__(self, cols, rows, cell_w=1.25, cell_h=0.75, gap_x=0.42, gap_y=0.38, verdict=None,
                 verdict_kind="good", margin=0.12, top_extra=0.0, bottom_extra=0.0, legend_rows=None,
                 legend_ncol=None):
        configure()
        self.legend_columns = legend_ncol  # None: 3 columns for more than four entries, else one row
        self.cols, self.rows = cols, rows
        self.cw, self.ch, self.gx, self.gy = cell_w, cell_h, gap_x, gap_y
        self.margin = margin
        self.badge_h = 0.30 if verdict else 0.0
        self.top_extra = top_extra
        self.bottom_extra = bottom_extra
        self.width = 2 * margin + cols * cell_w + (cols - 1) * gap_x
        self.body_h = rows * cell_h + (rows - 1) * gap_y
        self.legend_h = 0.42 if legend_rows is None else 0.06 + 0.17 * legend_rows
        self.height = margin + self.badge_h + top_extra + self.body_h + bottom_extra + self.legend_h + margin
        self.segments = []
        self.fig = plt.figure(figsize=(self.width, self.height))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, self.width)
        self.ax.set_ylim(0, self.height)
        self.ax.axis("off")
        self.blocks = {}
        self.labels = []
        self.used_roles = []
        self.used_lines = []
        self.other_texts = []
        self.verdict = verdict
        self.verdict_kind = verdict_kind
        if verdict:
            self._badge()

    # -- geometry -------------------------------------------------------------------------------------------------
    def cell_xy(self, col, row):
        x = self.margin + col * (self.cw + self.gx)
        top = self.height - self.margin - self.badge_h - self.top_extra
        y = top - (row + 1) * self.ch - row * self.gy
        return x, y

    # -- elements -------------------------------------------------------------------------------------------------
    def block(self, key, col, row, title, lines=(), role="program", colspan=1, rowspan=1, dx=0.0, dy=0.0, w=None,
              h=None):
        x, y = self.cell_xy(col, row + rowspan - 1)
        bw = colspan * self.cw + (colspan - 1) * self.gx if w is None else w
        bh = rowspan * self.ch + (rowspan - 1) * self.gy if h is None else h
        if h is not None:  # keep the block's top edge at the cell's top edge
            y = y + (rowspan * self.ch + (rowspan - 1) * self.gy) - bh
        b = Block(self, key, x + dx, y + dy, bw, bh, title, list(lines), role)
        _, edge, fill, ls = ROLES[role]
        self.ax.add_patch(FancyBboxPatch((b.x, b.y), bw, bh, boxstyle="round,pad=0,rounding_size=0.05",
                                         linewidth=1.0, edgecolor=edge, facecolor=fill, linestyle=ls, zorder=2))
        n = 1 + len(b.lines)
        line_h = FONT_SIZE * LINE_SPACING / 72.0
        y0 = b.y + bh / 2 + (n - 1) * line_h / 2
        t = self.ax.text(b.x + bw / 2, y0, title, ha="center", va="center", fontsize=FONT_SIZE,
                         fontweight="bold", color=COLORS["text"], zorder=3)
        b.texts.append(t)
        for i, ln in enumerate(b.lines):
            t = self.ax.text(b.x + bw / 2, y0 - (i + 1) * line_h, ln, ha="center", va="center",
                             fontsize=FONT_SIZE, color=COLORS["text"], zorder=3)
            b.texts.append(t)
        self.blocks[key] = b
        if role not in self.used_roles:
            self.used_roles.append(role)
        return b

    def link(self, a, b, sa="r", sb="l", fa=0.5, fb=0.5, label=None, kind="data", via=None, label_at=None,
             label_side="above", label_dx=0.0, label_dy=0.0, arrow=True, both=False):
        """Arrow from block a (side sa) to block b (side sb). `via` is a list of extra corner points (inches);
        without it the route is straight, or one elbow pair through the middle. `label_at` picks the segment index
        for the label (default: the longest)."""
        A = self.blocks[a].side(sa, fa) if isinstance(a, str) else a
        B = self.blocks[b].side(sb, fb) if isinstance(b, str) else b
        pts = [A]
        if via:
            pts.extend(via)
        elif abs(A[0] - B[0]) > 1e-6 and abs(A[1] - B[1]) > 1e-6:
            if sa in ("l", "r") and sb in ("l", "r"):
                xm = (A[0] + B[0]) / 2
                pts += [(xm, A[1]), (xm, B[1])]
            elif sa in ("t", "b") and sb in ("t", "b"):
                ym = (A[1] + B[1]) / 2
                pts += [(A[0], ym), (B[0], ym)]
            elif sa in ("l", "r"):
                pts += [(B[0], A[1])]
            else:
                pts += [(A[0], B[1])]
        pts.append(B)
        _, color, ls = LINES[kind]
        link_id = len(self.segments)
        a_key = a if isinstance(a, str) else None
        b_key = b if isinstance(b, str) else None
        nseg = len(pts) - 1
        for k, (p, q) in enumerate(zip(pts[:-1], pts[1:])):
            self.segments.append(dict(p=p, q=q, a=a_key, b=b_key, first=(k == 0), last=(k == nseg - 1),
                                      link=link_id, label=None))
        for p, q in zip(pts[:-2], pts[1:-1]):
            self.ax.add_line(Line2D([p[0], q[0]], [p[1], q[1]], color=color, linewidth=1.0, linestyle=ls,
                                    zorder=1, solid_capstyle="butt"))
        p, q = pts[-2], pts[-1]
        style = "<|-|>" if both else ("-|>" if arrow else "-")
        self.ax.annotate("", xy=q, xytext=p, zorder=1,
                         arrowprops=dict(arrowstyle=style, color=color, linewidth=1.0, linestyle=ls,
                                         shrinkA=0, shrinkB=0, mutation_scale=7))
        if kind not in self.used_lines:
            self.used_lines.append(kind)
        if label:
            segs = list(zip(pts[:-1], pts[1:]))
            i = label_at if label_at is not None else max(
                range(len(segs)), key=lambda k: abs(segs[k][0][0] - segs[k][1][0]) + abs(segs[k][0][1] - segs[k][1][1]))
            (x1, y1), (x2, y2) = segs[i]
            xm, ym = (x1 + x2) / 2 + label_dx, (y1 + y2) / 2 + label_dy
            horizontal = abs(y1 - y2) < 1e-6
            if horizontal:
                va = "bottom" if label_side == "above" else "top"
                off = 0.03 if label_side == "above" else -0.03
                t = self.ax.text(xm, ym + off, label, ha="center", va=va, fontsize=FONT_SIZE,
                                 color=COLORS["text"], zorder=4, linespacing=1.15,
                                 bbox=dict(boxstyle="square,pad=0.05", facecolor="white", edgecolor="none"))
            else:
                ha = "left" if label_side != "left" else "right"
                off = 0.05 if ha == "left" else -0.05
                t = self.ax.text(xm + off, ym, label, ha=ha, va="center", fontsize=FONT_SIZE,
                                 color=COLORS["text"], zorder=4, linespacing=1.15,
                                 bbox=dict(boxstyle="square,pad=0.05", facecolor="white", edgecolor="none"))
            self.labels.append(t)
            for s in self.segments:
                if s["link"] == link_id:
                    s["label"] = t
        return pts

    def iface(self, a, b, itf, **kw):
        """Arrow that carries a named interface (flow_interfaces.py): the label gives the word format on its first
        line and the rate on its second, and the line style follows the interface's kind (data or control)."""
        kw.setdefault("label", itf.label())
        kw.setdefault("kind", itf.kind)
        return self.link(a, b, **kw)

    def domain(self, keys, label, pad=0.10, label_pos="top"):
        """Frame a clock domain: a dashed frame around its blocks with the domain's name and clock on its edge."""
        return self.group(keys, label, color=COLORS["teal_accent"], pad=pad, label_pos=label_pos)

    def note(self, x, y, text, ha="left", va="center", color=None, style="normal"):
        """Free text in inches (e.g. a remark beside a block)."""
        t = self.ax.text(x, y, text, ha=ha, va=va, fontsize=FONT_SIZE, color=color or COLORS["text"],
                         fontstyle=style, zorder=4, linespacing=1.2)
        self.other_texts.append(t)
        return t

    def group(self, keys, label, color=None, pad=0.08, label_pos="top"):
        """Dashed frame around blocks, e.g. 'FPGA' or 'RK3399', with a label on its top or bottom edge."""
        bs = [self.blocks[k] for k in keys]
        x0 = min(b.x for b in bs) - pad
        y0 = min(b.y for b in bs) - pad
        x1 = max(b.x + b.w for b in bs) + pad
        y1 = max(b.y + b.h for b in bs) + pad
        c = color or COLORS["annotation"]
        self.ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=0.06",
                                         linewidth=0.8, edgecolor=c, facecolor="none", linestyle=(0, (4, 2)),
                                         zorder=0.5))
        if label_pos == "top":
            t = self.ax.text(x0 + 0.06, y1 - 0.005, label, ha="left", va="top", fontsize=FONT_SIZE, color=c,
                             zorder=4, bbox=dict(boxstyle="square,pad=0.03", facecolor="white", edgecolor="none"))
        else:
            t = self.ax.text(x0 + 0.06, y0 + 0.005, label, ha="left", va="bottom", fontsize=FONT_SIZE, color=c,
                             zorder=4, bbox=dict(boxstyle="square,pad=0.03", facecolor="white", edgecolor="none"))
        self.other_texts.append(t)
        return (x0, y0, x1, y1)

    def _badge(self):
        edge, fill = VERDICTS[self.verdict_kind]
        t = self.ax.text(self.margin, self.height - self.margin - 0.02, self.verdict, ha="left", va="top",
                         fontsize=FONT_SIZE, color=COLORS["text"], zorder=5,
                         bbox=dict(boxstyle="round,pad=0.25,rounding_size=0.08", facecolor=fill, edgecolor=edge,
                                   linewidth=1.0))
        self.other_texts.append(t)

    def legend(self, extra=()):
        handles = []
        for r in self.used_roles:
            name, edge, fill, ls = ROLES[r]
            handles.append(Patch(facecolor=fill, edgecolor=edge, linestyle=ls, linewidth=1.0, label=name))
        for k in self.used_lines:
            name, color, ls = LINES[k]
            handles.append(Line2D([0], [0], color=color, linestyle=ls, linewidth=1.0, label=name))
        handles.extend(extra)
        ncol = self.legend_columns or (3 if len(handles) > 4 else max(1, len(handles)))
        leg = self.ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(self.margin / self.width, 0.0),
                             ncol=ncol, frameon=False, fontsize=FONT_SIZE, handlelength=1.6, handleheight=0.8,
                             columnspacing=1.2, borderaxespad=0.15)
        self.legend_artist = leg
        return leg

    # -- checks ---------------------------------------------------------------------------------------------------
    def check(self):
        """Return a list of problems found by measuring every text with the renderer."""
        self.fig.canvas.draw()
        r = self.fig.canvas.get_renderer()
        inv = self.ax.transData.inverted()

        def ext(artist):
            patch = artist.get_bbox_patch() if hasattr(artist, "get_bbox_patch") else None
            bb = (patch or artist).get_window_extent(renderer=r)
            (x0, y0), (x1, y1) = inv.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
            return (x0, y0, x1, y1)

        def seg_hits_box(p, q, box, eps=0.012):
            """Does the segment p-q enter the rectangle box shrunk by eps on every side?"""
            x0, y0, x1, y1 = box[0] + eps, box[1] + eps, box[2] - eps, box[3] - eps
            if x0 >= x1 or y0 >= y1:
                return False
            sx0, sx1 = sorted((p[0], q[0]))
            sy0, sy1 = sorted((p[1], q[1]))
            if sx1 - sx0 < 1e-9:  # vertical
                return x0 < sx0 < x1 and sy0 < y1 and sy1 > y0
            if sy1 - sy0 < 1e-9:  # horizontal
                return y0 < sy0 < y1 and sx0 < x1 and sx1 > x0
            return sx0 < x1 and sx1 > x0 and sy0 < y1 and sy1 > y0

        def overlap(a, b, tol=0.0):
            return a[0] < b[2] - tol and b[0] < a[2] - tol and a[1] < b[3] - tol and b[1] < a[3] - tol

        problems = []
        for b in self.blocks.values():
            for t in b.texts:
                e = ext(t)
                inner = (b.x + PAD_IN, b.y + 0.02, b.x + b.w - PAD_IN, b.y + b.h - 0.02)
                if e[0] < inner[0] or e[2] > inner[2] or e[1] < inner[1] or e[3] > inner[3]:
                    problems.append(f"text '{t.get_text()}' does not fit block '{b.key}'")
        keys = list(self.blocks)
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                if overlap(self.blocks[keys[i]].bbox, self.blocks[keys[j]].bbox, tol=0.005):
                    problems.append(f"blocks '{keys[i]}' and '{keys[j]}' overlap")
        lab = [(t, ext(t)) for t in self.labels]
        for t, e in lab:
            for b in self.blocks.values():
                if overlap(e, b.bbox, tol=0.01):
                    problems.append(f"label '{t.get_text()}' overlaps block '{b.key}'")
        for i in range(len(lab)):
            for j in range(i + 1, len(lab)):
                if overlap(lab[i][1], lab[j][1], tol=0.01):
                    problems.append(f"labels '{lab[i][0].get_text()}' and '{lab[j][0].get_text()}' overlap")
        for t in self.other_texts:
            e = ext(t)
            for b in self.blocks.values():
                if overlap(e, b.bbox, tol=0.01):
                    problems.append(f"text '{t.get_text()[:40]}' overlaps block '{b.key}'")
            for t2, e2 in lab:
                if overlap(e, e2, tol=0.01):
                    problems.append(f"text '{t.get_text()[:40]}' overlaps label '{t2.get_text()}'")
        others = [(t, ext(t)) for t in self.other_texts]
        for i in range(len(others)):
            for j in range(i + 1, len(others)):
                if overlap(others[i][1], others[j][1], tol=0.01):
                    problems.append(f"texts '{others[i][0].get_text()[:30]}' and '{others[j][0].get_text()[:30]}' "
                                    "overlap")
        for s in self.segments:
            p, q = s["p"], s["q"]
            name = f"line {s['a']} -> {s['b']}"
            for b in self.blocks.values():
                if b.key == s["a"] and s["first"]:
                    # the first segment starts on its own block's edge; it may not run back into it
                    if seg_hits_box(p, q, b.bbox, eps=0.03):
                        problems.append(f"{name} runs into its own source block")
                    continue
                if b.key == s["b"] and s["last"]:
                    if seg_hits_box(p, q, b.bbox, eps=0.03):
                        problems.append(f"{name} runs through its target block")
                    continue
                if seg_hits_box(p, q, b.bbox):
                    problems.append(f"{name} runs through block '{b.key}'")
            for t, e in lab:
                if t is s["label"]:
                    continue
                if seg_hits_box(p, q, e, eps=0.0):
                    problems.append(f"{name} runs through the label '{t.get_text()}'")
            for t, e in others:
                if seg_hits_box(p, q, e, eps=0.0):
                    problems.append(f"{name} runs through the text '{t.get_text()[:30]}'")
        for i in range(len(self.segments)):
            for j in range(i + 1, len(self.segments)):
                s1, s2 = self.segments[i], self.segments[j]
                if s1["link"] == s2["link"]:
                    continue
                (a1, b1), (a2, b2) = (s1["p"], s1["q"]), (s2["p"], s2["q"])
                v1, v2 = abs(a1[0] - b1[0]) < 1e-6, abs(a2[0] - b2[0]) < 1e-6
                h1, h2 = abs(a1[1] - b1[1]) < 1e-6, abs(a2[1] - b2[1]) < 1e-6
                if v1 and v2 and abs(a1[0] - a2[0]) < 0.02:
                    lo, hi = max(min(a1[1], b1[1]), min(a2[1], b2[1])), min(max(a1[1], b1[1]), max(a2[1], b2[1]))
                    if hi - lo > 0.03:
                        problems.append(f"lines {s1['a']}->{s1['b']} and {s2['a']}->{s2['b']} run on top of each "
                                        "other (vertical)")
                if h1 and h2 and abs(a1[1] - a2[1]) < 0.02:
                    lo, hi = max(min(a1[0], b1[0]), min(a2[0], b2[0])), min(max(a1[0], b1[0]), max(a2[0], b2[0]))
                    if hi - lo > 0.03:
                        problems.append(f"lines {s1['a']}->{s1['b']} and {s2['a']}->{s2['b']} run on top of each "
                                        "other (horizontal)")
        allt = [t for b in self.blocks.values() for t in b.texts] + self.labels + self.other_texts
        for t in allt:
            e = ext(t)
            if e[0] < 0 or e[1] < 0 or e[2] > self.width or e[3] > self.height:
                problems.append(f"text '{t.get_text()[:40]}' leaves the canvas")
        if hasattr(self, "legend_artist"):
            le = ext(self.legend_artist)
            for b in self.blocks.values():
                if overlap(le, b.bbox, tol=0.01):
                    problems.append(f"legend overlaps block '{b.key}'")
            if le[2] > self.width + 1e-3:
                problems.append("legend leaves the canvas on the right")
        return problems

    def save(self, path_stem, strict=True):
        if not hasattr(self, "legend_artist"):
            self.legend()
        problems = self.check()
        for p in problems:
            print("   PROBLEM:", p)
        if problems and strict:
            raise SystemExit(f"{Path(path_stem).name}: {len(problems)} layout problems")
        out = Path(path_stem)
        out.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(out.with_suffix(".png"), dpi=600)
        self.fig.savefig(out.with_suffix(".pdf"))
        plt.close(self.fig)
        return problems


def preview(png_path, out_path, scale=0.25):
    """Downscaled copy of a 600-dpi PNG for viewing."""
    from PIL import Image
    im = Image.open(png_path)
    im.resize((max(1, int(im.size[0] * scale)), max(1, int(im.size[1] * scale))), Image.LANCZOS).save(out_path)
    return out_path
