"""Usability review 4.1: plots keep a usable height (a plot panel is at least 200 px tall, and the column of plots
scrolls when they do not fit), and grid labels are thinned when they would come closer than 14 px vertically or touch
horizontally, so that a short or narrow plot never piles its labels on top of each other. Argument: the frontend
folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("web/style.css", [
    ('''.plots {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
}''',
     '''.plots {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow-y: auto;  /* plots that do not fit at their least height scroll, rather than shrink to slivers */
}'''),
    ('''.plot {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
}''',
     '''/* A plot panel is never less than 200 px tall (usability review 4.1); a minimized one is only its heading. */
.plot {
    flex: 1;
    min-height: 200px;
    display: flex;
    flex-direction: column;
}

.plot.minimized {
    min-height: 0;
}'''),
])

PLOT_GRID = ('''    gridX(x, label) {
        const c = this.ctx, X = Math.round(this.m.l + x) + 0.5;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(X, this.m.t); c.lineTo(X, this.m.t + this.ph); c.stroke();
        if (label !== null) {
            c.fillStyle = cssVar("--text2");
            c.textAlign = "center"; c.textBaseline = "top";
            c.fillText(label, X, this.m.t + this.ph + 6);
        }
    }

    gridY(y, label) {
        const c = this.ctx, Y = Math.round(this.m.t + y) + 0.5;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(this.m.l, Y); c.lineTo(this.m.l + this.pw, Y); c.stroke();
        if (label !== null) {
            c.fillStyle = cssVar("--text2");
            c.textAlign = "right"; c.textBaseline = "middle";
            c.fillText(label, this.m.l - 6, Y);
        }
    }''',
             '''    gridX(x, label) {
        const c = this.ctx, X = Math.round(this.m.l + x) + 0.5;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(X, this.m.t); c.lineTo(X, this.m.t + this.ph); c.stroke();
        if (label !== null && this.roomX(X, label)) {
            c.fillStyle = cssVar("--text2");
            c.textAlign = "center"; c.textBaseline = "top";
            c.fillText(label, X, this.m.t + this.ph + 6);
        }
    }

    gridY(y, label) {
        const c = this.ctx, Y = Math.round(this.m.t + y) + 0.5;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(this.m.l, Y); c.lineTo(this.m.l + this.pw, Y); c.stroke();
        if (label !== null && this.roomY(Y)) {
            c.fillStyle = cssVar("--text2");
            c.textAlign = "right"; c.textBaseline = "middle";
            c.fillText(label, this.m.l - 6, Y);
        }
    }

    // Label thinning (usability review 4.1): a grid label is drawn only when it keeps 14 px from the last y label, or
    // 6 px from the last x label's end; the grid line itself is always drawn. begin() starts afresh.
    roomY(Y) {
        if (this.lastLabelY !== undefined && Math.abs(Y - this.lastLabelY) < 14) return false;
        this.lastLabelY = Y;
        return true;
    }

    roomX(X, label) {
        const tm = this.ctx.measureText(label), w = tm && tm.width ? tm.width : 7 * String(label).length;
        if (this.lastLabelXEnd !== undefined && Math.abs(X - this.lastLabelX) < (w + this.lastLabelW) / 2 + 6)
            return false;
        this.lastLabelX = X; this.lastLabelW = w; this.lastLabelXEnd = X + w / 2;
        return true;
    }''')

patch("web/plot.js", [
    PLOT_GRID,
    ('''    begin() {
        const c = this.ctx;
        c.clearRect(0, 0, this.w, this.h);''',
     '''    begin() {
        const c = this.ctx;
        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)
        c.clearRect(0, 0, this.w, this.h);'''),
])

patch("web/lockin.js", [
    ('''    begin() {
        const c = this.ctx;
        c.clearRect(0, 0, this.w, this.h);''',
     '''    begin() {
        const c = this.ctx;
        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)
        c.clearRect(0, 0, this.w, this.h);'''),
    ('''        c.fillStyle = cssVar("--text2"); c.textAlign = "center"; c.textBaseline = "top";
        c.fillText(label, X, this.m.t + this.ph + 6);
    }''',
     '''        if (!this.roomX(X, label)) return;
        c.fillStyle = cssVar("--text2"); c.textAlign = "center"; c.textBaseline = "top";
        c.fillText(label, X, this.m.t + this.ph + 6);
    }'''),
    ('''        c.fillStyle = cssVar("--text2"); c.textAlign = "right"; c.textBaseline = "middle";
        c.fillText(label, this.m.l - 6, Y);
    }''',
     '''        if (!this.roomY(Y)) return;
        c.fillStyle = cssVar("--text2"); c.textAlign = "right"; c.textBaseline = "middle";
        c.fillText(label, this.m.l - 6, Y);
    }

    // Label thinning (usability review 4.1; the same as plot.js): a label keeps 14 px from the last y label, or 6 px
    // from the last x label; the grid line itself is always drawn.
    roomY(Y) {
        if (this.lastLabelY !== undefined && Math.abs(Y - this.lastLabelY) < 14) return false;
        this.lastLabelY = Y;
        return true;
    }

    roomX(X, label) {
        const tm = this.ctx.measureText(label), w = tm && tm.width ? tm.width : 7 * String(label).length;
        if (this.lastLabelXEnd !== undefined && Math.abs(X - this.lastLabelX) < (w + this.lastLabelW) / 2 + 6)
            return false;
        this.lastLabelX = X; this.lastLabelW = w; this.lastLabelXEnd = X + w / 2;
        return true;
    }'''),
])
