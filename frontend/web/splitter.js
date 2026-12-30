// Movable separators between a page's plots and its side bars (notes/framework/interfaces.md, Section 9.5). The user
// asked for them, provided they cost no performance: while the separator is dragged only a thin guide line moves, and
// the side bar takes its new width once, when the button is released, so the plots are laid out and drawn again once,
// as after a change of the window's size. The width is kept per page and side bar in the browser's storage
// (scm-ui:<page>:side-width-<n>, as header.js keeps the folding boxes); a double click on the separator, or Home while
// it has the focus, gives the side bar its usual width again; the arrow keys move it by 16 px. A side bar keeps at
// least 80 % of its usual width (its forms are laid out for it) and the plots at least PLOTS_MIN px, and a side bar
// takes at most 60 % of the window's row. Where a page stacks its side bar above the plots (a narrow window: the
// layout is not a row any more), the separator hides and the side bar takes the page's own width.
//
// A page whose panel stands above its plots (class upper-panel: the Generator page's block diagram, framework_plan.md,
// Section 100.11) gets a separator across the page between them, which sets the panel's height the same way: a guide
// line while it is dragged, the height on release, kept as scm-ui:<page>:upper-height, a double click or Home for the
// panel's own height, the arrow keys up and down by 16 px; the panel keeps at least UPPER_MIN px and the plots at
// least LOWER_MIN px.
//
// Each plot of the plots' column gets a separator under it that sets that plot's height alone, the column scrolling
// when the plots no longer fit (the plots' heights below; interfaces.md, Section 9.5, item 7).
(() => {
    "use strict";
    const main = document.querySelector("body > main") || document.querySelector("main");
    if (!main) return;
    const plots = [...main.children].find(e => e.classList.contains("plots"));
    if (!plots) return;
    const asides = [...main.children].filter(e => e.tagName === "ASIDE");
    const here = location.pathname.replace(/\/+$/, "") || "/";
    const store = (() => { try { return window.localStorage; } catch { return null; } })();
    const PLOTS_MIN = 400, STEP = 16;
    const row = () => getComputedStyle(main).display === "flex" && getComputedStyle(main).flexDirection !== "column";

    asides.forEach((aside, n) => {
        // a side bar before the plots is on the left: its separator follows it; one after them is on the right
        const left = !!(aside.compareDocumentPosition(plots) & Node.DOCUMENT_POSITION_FOLLOWING);
        const sep = document.createElement("div");
        sep.className = "splitter";
        sep.setAttribute("role", "separator");
        sep.setAttribute("aria-orientation", "vertical");
        sep.setAttribute("aria-label", "Side panel width");
        sep.tabIndex = 0;
        sep.title = "Drag to change the side panel's width; double-click for its usual width";
        if (left) aside.after(sep); else aside.before(sep);
        const storeKey = `scm-ui:${here}:side-width-${n}`;
        let wanted = null;  // the width chosen (px), null for the page's own

        // The side bar's usual width: the page's own rule, measured without the width chosen.
        const usual = () => {
            const w = aside.style.width;
            aside.style.width = "";
            const u = aside.getBoundingClientRect().width;
            aside.style.width = w;
            return u;
        };
        const limits = () => {
            const u = usual();
            const others = asides.filter(a => a !== aside).reduce((s, a) => s + a.getBoundingClientRect().width, 0);
            const room = main.clientWidth - others - plots.getBoundingClientRect().width -
                aside.getBoundingClientRect().width;  // the padding and gaps of the row
            const free = main.clientWidth - others - room - PLOTS_MIN;
            const min = Math.round(0.8 * u);
            return {min, max: Math.max(min, Math.round(Math.min(free, 0.6 * main.clientWidth)))};
        };
        const clamp = (w, lim) => Math.min(lim.max, Math.max(lim.min, w));
        // The width in force: the one chosen, held within the limits of the window as it is, or the page's own.
        const apply = () => {
            if (!row()) { sep.hidden = true; aside.style.width = ""; return; }
            sep.hidden = false;
            aside.style.width = wanted === null ? "" : `${clamp(wanted, limits())}px`;
            sep.setAttribute("aria-valuenow", String(Math.round(aside.getBoundingClientRect().width)));
        };
        const choose = w => {
            wanted = w === null ? null : Math.round(w);
            if (store) {
                if (wanted === null) store.removeItem(storeKey); else store.setItem(storeKey, String(wanted));
            }
            apply();
        };
        const saved = store ? Number(store.getItem(storeKey)) : 0;
        if (saved > 0) wanted = saved;
        apply();
        window.addEventListener("resize", apply);

        sep.addEventListener("pointerdown", e => {
            if (e.button !== 0 || !row()) return;
            e.preventDefault();
            sep.setPointerCapture(e.pointerId);
            sep.focus();
            const lim = limits(), box = aside.getBoundingClientRect(), area = main.getBoundingClientRect(), x0 = e.clientX;
            const edge = w => left ? box.left + w : box.right - w;  // the separator's position for a width w
            const guide = document.createElement("div");
            guide.className = "splitter-guide";
            guide.style.top = `${area.top}px`;
            guide.style.height = `${area.height}px`;
            guide.style.left = "0px";
            let width = box.width;
            const place = () => { guide.style.transform = `translateX(${Math.round(edge(width)) - 1}px)`; };
            place();
            document.body.appendChild(guide);
            document.body.classList.add("splitter-dragging");
            const move = ev => {
                // the width follows the pointer's movement from where it took the separator, so a grab anywhere on
                // it does not make the side bar jump
                width = clamp(box.width + (left ? ev.clientX - x0 : x0 - ev.clientX), lim);
                place();
            };
            const end = (keep) => {
                sep.removeEventListener("pointermove", move);
                sep.removeEventListener("pointerup", up);
                sep.removeEventListener("pointercancel", cancel);
                guide.remove();
                document.body.classList.remove("splitter-dragging");
                if (keep && Math.abs(width - box.width) >= 1) choose(width);
            };
            const up = () => end(true), cancel = () => end(false);
            sep.addEventListener("pointermove", move);
            sep.addEventListener("pointerup", up);
            sep.addEventListener("pointercancel", cancel);
        });
        sep.addEventListener("dblclick", () => choose(null));
        sep.addEventListener("keydown", e => {
            if (!row()) return;
            const w = aside.getBoundingClientRect().width;
            // the arrows move the separator: on a right-hand side bar, right narrows it; on a left-hand one, widens it
            const towards = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
            if (towards) {
                e.preventDefault();
                choose(clamp(w + (left ? towards : -towards) * STEP, limits()));
            } else if (e.key === "Home") {
                e.preventDefault();
                choose(null);
            }
        });
    });

    // ---- the plots' heights ---------------------------------------------------------------------------------------
    // Under each plot of the column (a plot panel, or a row that holds plot panels side by side: the Generator page's
    // preview, the Lock-in page's time plot with its X-Y plot) a separator across the column, in its 6 px gap
    // (interfaces.md, Section 9.5, item 7). The user's choices: on every page; each plot keeps its least height, 170 px
    // of plot (style.css, .plot); a drag changes the plot dragged alone, and the column's scrolling takes what no
    // longer fits. So that it changes that plot alone, every other plot shown that has no height of its own yet keeps
    // the height it has at that moment. A guide line while it is dragged, the height on release, kept per page as
    // scm-ui:<page>:plot-heights (the plot's id, or its place in the column); a double click or Home gives every plot
    // of the column the page's own height again; the arrow keys up and down by 16 px. The separator hides with its plot
    // (a panel hidden until a result needs it), beside a minimized one, and while a plot is maximized (style.css).
    const PLOT_MIN = 170;
    const isPlot = e => e.classList.contains("panel") && e.classList.contains("plot");
    const items = [...plots.children].filter(e => isPlot(e) || e.querySelector(".panel.plot"));
    if (items.length) {
        const hKey = `scm-ui:${here}:plot-heights`;
        const keyOf = n => items[n].id || `n${n}`;
        let heights = {};
        try { heights = JSON.parse((store && store.getItem(hKey)) || "{}") || {}; } catch { heights = {}; }
        const shown = item => !item.hidden && !item.classList.contains("minimized") &&
            getComputedStyle(item).display !== "none";
        // What a box's padding and border add to the height its CSS sizes give (its min-height, its flex basis): the
        // heights here are the boxes' outer heights, as getBoundingClientRect gives them.
        const px = v => parseFloat(v) || 0;
        const boxExtra = cs => cs.boxSizing === "border-box" ? 0 :
            px(cs.paddingTop) + px(cs.paddingBottom) + px(cs.borderTopWidth) + px(cs.borderBottomWidth);
        // A plot panel's own least height: its CSS min-height (170 px of plot, more where a page asks it), with its
        // padding and border.
        const ownLeast = d => {
            const cs = getComputedStyle(d);
            return Math.max(PLOT_MIN, px(cs.minHeight)) + boxExtra(cs);
        };
        // An item's least height: each of its plots at its own least, with what lies above and below that plot in the
        // item as it is now (a heading panel over the Lock-in page's X-Y plot).
        const least = item => {
            const h = item.getBoundingClientRect().height;
            const panels = isPlot(item) ? [item] : [...item.querySelectorAll(".panel.plot")];
            return Math.ceil(panels.reduce((m, d) => Math.max(m, h - d.getBoundingClientRect().height + ownLeast(d)),
                                           PLOT_MIN));
        };
        const most = () => 4 * window.innerHeight;  // so that a held arrow key cannot run a plot away
        const clampH = (h, lo) => Math.min(Math.max(lo, most()), Math.max(lo, h));
        const seps = [];
        const put = () => items.forEach((item, n) => {
            const h = heights[keyOf(n)];
            if (h > 0) {
                item.dataset.plotH = String(h);  // the outer height; the flex basis is the box's own (style.css)
                item.style.setProperty("--plot-h", `${Math.max(0, h - boxExtra(getComputedStyle(item)))}px`);
            } else {
                delete item.dataset.plotH;
                item.style.removeProperty("--plot-h");
            }
        });
        const sync = () => {
            const maxed = plots.classList.contains("maximized");
            items.forEach((item, n) => {
                const sep = seps[n];
                const hide = maxed || !shown(item);
                if (sep.hidden !== hide) sep.hidden = hide;
                if (!hide) sep.setAttribute("aria-valuenow", String(Math.round(item.getBoundingClientRect().height)));
            });
        };
        const save = () => {
            if (!store) return;
            if (Object.keys(heights).length) store.setItem(hKey, JSON.stringify(heights)); else store.removeItem(hKey);
        };
        const choose = (n, h) => {
            // the other plots shown keep the heights they have now, measured before this one changes
            items.forEach((o, m) => {
                if (m !== n && !(heights[keyOf(m)] > 0) && shown(o)) {
                    heights[keyOf(m)] = Math.round(o.getBoundingClientRect().height);
                }
            });
            heights[keyOf(n)] = Math.round(h);
            put();
            save();
            sync();
        };
        const reset = () => {
            heights = {};
            put();
            save();
            sync();
        };

        items.forEach((item, n) => {
            const sep = document.createElement("div");
            sep.className = "plot-sizer";
            sep.setAttribute("role", "separator");
            sep.setAttribute("aria-orientation", "horizontal");
            sep.setAttribute("aria-label", "Plot height");
            sep.tabIndex = 0;
            sep.title = "Drag to change this plot's height; double-click for the page's own heights";
            item.after(sep);
            seps.push(sep);
            sep.addEventListener("pointerdown", e => {
                if (e.button !== 0 || sep.hidden) return;
                e.preventDefault();
                sep.setPointerCapture(e.pointerId);
                sep.focus();
                const box = item.getBoundingClientRect(), area = plots.getBoundingClientRect(), y0 = e.clientY;
                const lo = least(item);
                const guide = document.createElement("div");
                guide.className = "splitter-guide splitter-guide-h";
                guide.style.left = `${area.left}px`;
                guide.style.width = `${area.width}px`;
                guide.style.top = "0px";
                let height = box.height;
                // the guide at the plot's lower edge plus half the gap, where the separator's line is
                const place = () => { guide.style.transform = `translateY(${Math.round(box.top + height + 2)}px)`; };
                place();
                document.body.appendChild(guide);
                document.body.classList.add("splitter-dragging-h");
                const move = ev => {
                    height = clampH(box.height + ev.clientY - y0, lo);
                    place();
                };
                const end = keep => {
                    sep.removeEventListener("pointermove", move);
                    sep.removeEventListener("pointerup", up);
                    sep.removeEventListener("pointercancel", cancel);
                    guide.remove();
                    document.body.classList.remove("splitter-dragging-h");
                    if (keep && Math.abs(height - box.height) >= 1) choose(n, height);
                };
                const up = () => end(true), cancel = () => end(false);
                sep.addEventListener("pointermove", move);
                sep.addEventListener("pointerup", up);
                sep.addEventListener("pointercancel", cancel);
            });
            sep.addEventListener("dblclick", reset);
            sep.addEventListener("keydown", e => {
                if (sep.hidden) return;
                const towards = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
                if (towards) {
                    e.preventDefault();
                    choose(n, clampH(item.getBoundingClientRect().height + towards * STEP, least(item)));
                } else if (e.key === "Home") {
                    e.preventDefault();
                    reset();
                }
            });
        });
        put();
        sync();
        // a panel shown, hidden, minimized or maximized: its separator follows
        const watch = new MutationObserver(sync);
        items.forEach(item => watch.observe(item, {attributes: true, attributeFilter: ["hidden", "class", "style"]}));
        watch.observe(plots, {attributes: true, attributeFilter: ["class"]});
    }

    // ---- a panel above the plots ----------------------------------------------------------------------------------
    const upper = [...main.children].find(e => e.classList.contains("upper-panel"));
    if (!upper) return;
    const UPPER_MIN = 120, LOWER_MIN = 240;
    const sep = document.createElement("div");
    sep.className = "splitter splitter-h";
    sep.setAttribute("role", "separator");
    sep.setAttribute("aria-orientation", "horizontal");
    sep.setAttribute("aria-label", "Upper panel height");
    sep.tabIndex = 0;
    sep.title = "Drag to change the upper panel's height; double-click for its usual height";
    upper.after(sep);
    const storeKey = `scm-ui:${here}:upper-height`;
    let wanted = null;  // the height chosen (px), null for the page's own
    // The column's height inside its padding, less the gap the separator lies in and the plots' least height.
    const limits = () => {
        const cs = getComputedStyle(main);
        const inner = main.clientHeight - (parseFloat(cs.paddingTop) || 0) - (parseFloat(cs.paddingBottom) || 0);
        const gap = parseFloat(cs.rowGap) || 0;
        return {min: UPPER_MIN, max: Math.max(UPPER_MIN, Math.round(inner - gap - LOWER_MIN))};
    };
    const clamp = (h, lim) => Math.min(lim.max, Math.max(lim.min, h));
    const apply = () => {
        upper.style.height = wanted === null ? "" : `${clamp(wanted, limits())}px`;
        upper.style.maxHeight = wanted === null ? "" : "none";
        sep.setAttribute("aria-valuenow", String(Math.round(upper.getBoundingClientRect().height)));
    };
    const choose = h => {
        wanted = h === null ? null : Math.round(h);
        if (store) {
            if (wanted === null) store.removeItem(storeKey); else store.setItem(storeKey, String(wanted));
        }
        apply();
    };
    const saved = store ? Number(store.getItem(storeKey)) : 0;
    if (saved > 0) wanted = saved;
    apply();
    window.addEventListener("resize", apply);

    sep.addEventListener("pointerdown", e => {
        if (e.button !== 0) return;
        e.preventDefault();
        sep.setPointerCapture(e.pointerId);
        sep.focus();
        const lim = limits(), box = upper.getBoundingClientRect(), area = main.getBoundingClientRect(), y0 = e.clientY;
        const guide = document.createElement("div");
        guide.className = "splitter-guide splitter-guide-h";
        guide.style.left = `${area.left}px`;
        guide.style.width = `${area.width}px`;
        guide.style.top = "0px";
        let height = box.height;
        // the guide at the panel's lower edge plus half the gap, where the separator's line is
        const place = () => { guide.style.transform = `translateY(${Math.round(box.top + height + 2)}px)`; };
        place();
        document.body.appendChild(guide);
        document.body.classList.add("splitter-dragging-h");
        const move = ev => {
            height = clamp(box.height + ev.clientY - y0, lim);
            place();
        };
        const end = keep => {
            sep.removeEventListener("pointermove", move);
            sep.removeEventListener("pointerup", up);
            sep.removeEventListener("pointercancel", cancel);
            guide.remove();
            document.body.classList.remove("splitter-dragging-h");
            if (keep && Math.abs(height - box.height) >= 1) choose(height);
        };
        const up = () => end(true), cancel = () => end(false);
        sep.addEventListener("pointermove", move);
        sep.addEventListener("pointerup", up);
        sep.addEventListener("pointercancel", cancel);
    });
    sep.addEventListener("dblclick", () => choose(null));
    sep.addEventListener("keydown", e => {
        const h = upper.getBoundingClientRect().height;
        const towards = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
        if (towards) {
            e.preventDefault();
            choose(clamp(h + towards * STEP, limits()));
        } else if (e.key === "Home") {
            e.preventDefault();
            choose(null);
        }
    });
})();
