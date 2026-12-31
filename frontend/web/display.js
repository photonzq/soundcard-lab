// Each page shares settings with the other tabs at this origin. Only the drawing is paced.
// A plot keeps the newest data until its next frame (interfaces.md, Section 9.7).
(() => {
    "use strict";
    const KEY = "scm-display";
    const REDRAW_CHOICES = [0, 30, 20, 15, 10];
    // The spectrogram's drawing (framework_plan.md, Section 156.9), gl, and the 3D views' (the 3D waterfall window's
    // and the FRA page's decay views'; Sections 156.11, 156.12 and 181.5, Settings' 3D drawing), wf: Automatic takes
    // WebGL2 where the browser draws it on a graphics processor, else the 2D canvas; WebGL wherever WebGL2 exists; 2D
    // never WebGL.
    const GL_CHOICES = ["auto", "2d", "webgl"];
    // The theme (framework_plan.md, Section 165.7): System follows the system's light or dark setting, Light and Dark
    // hold. theme_boot.js applies it in each page's head; a change here is passed to it below.
    const THEME_CHOICES = ["system", "light", "dark"];
    const store = (() => { try { return globalThis.localStorage || null; } catch { return null; } })();
    const listeners = [];
    // nextDraw's waiters, called after the next drawing of any scheduler (capture.js: a picture taken after the page
    // has drawn the plot without its cursor; framework_plan.md, Section 170.5)
    const drawWaiters = [];
    function drawn() {
        const now = drawWaiters.splice(0);
        for (const w of now) w();
    }

    function valid(s) {
        return {redraw: REDRAW_CHOICES.includes(s?.redraw) ? s.redraw : 0, lowPower: s?.lowPower === true,
                gl: GL_CHOICES.includes(s?.gl) ? s.gl : "auto", wf: GL_CHOICES.includes(s?.wf) ? s.wf : "auto",
                theme: THEME_CHOICES.includes(s?.theme) ? s.theme : "system"};
    }
    function read() {
        try { return valid(JSON.parse(store?.getItem(KEY) || "{}")); }
        catch { return valid({}); }
    }
    let settings = read();

    function update(next) {
        if (settings.redraw === next.redraw && settings.lowPower === next.lowPower && settings.gl === next.gl &&
            settings.wf === next.wf && settings.theme === next.theme) return;
        settings = next;
        for (const fn of listeners) {
            try { fn(settings); } catch (e) { console.error(e); }
        }
    }
    // the theme chosen here or in another tab reaches this page's head script, which sets the page's theme
    listeners.push(s => globalThis.ScmTheme?.set(s.theme));
    globalThis.addEventListener?.("storage", e => {
        if (e.key === KEY || e.key === null) update(read());  // clear() has no key
    });

    // scheduler(names, draw) gives request(which): it marks plots to be drawn, a name, a list of names, or all of
    // `names` for anything else (no argument, an event), and draw(set) then draws the marked ones together in one
    // animation frame, at most settings.redraw times a second. A hidden tab gets no animation frames, so what was marked
    // meanwhile is drawn once when the tab shows again.
    function scheduler(names, draw) {
        const dirty = new Set();
        let queued = false, timer = null, last = -Infinity;
        function ask() {
            if (queued || timer !== null || !dirty.size) return;
            queued = true;
            requestAnimationFrame(run);
        }
        function run(now) {
            queued = false;
            // A resize may have drawn everything via now(). Do not charge an empty frame
            // against the cap. A request since the resize still uses this callback.
            if (!dirty.size) return;
            const cap = settings.redraw;
            const wait = cap ? last + 1000 / cap - now : 0;
            // Allow for the browser rounding the frame timestamp. Sleep through long waits,
            // waking one frame early so the timer itself does not cost a refresh interval.
            if (wait > 0.5) {
                if (wait > 18) timer = setTimeout(() => { timer = null; ask(); }, wait - 16);
                else ask();
                return;
            }
            last = now;
            const due = new Set(dirty);
            dirty.clear();
            draw(due);  // requests made during drawing belong to the next frame
            drawn();
        }
        listeners.push(() => {
            if (timer !== null) { clearTimeout(timer); timer = null; }
            ask();  // a higher cap or a return to automatic applies to the pending picture too
        });
        const mark = which => {
            for (const p of typeof which === "string" ? [which] : Array.isArray(which) ? which : names) dirty.add(p);
        };
        const request = which => {
            mark(which);
            ask();
        };
        // now(which): what is marked is drawn at once, for a canvas that a resize has just emptied: the browser runs
        // resize observers after the frame's animation-frame callbacks, so a draw left for the next frame would show
        // the plot empty for a frame, and for as long as a window or a separator is dragged. A frame already asked for
        // then finds nothing marked.
        request.now = which => {
            mark(which);
            const due = new Set(dirty);
            dirty.clear();
            draw(due);
        };
        return request;
    }

    // Opaque canvases let a software compositor copy the pixels directly. Paint the same
    // backdrop a transparent canvas would show, blending the ancestor colours over the theme's canvas colour: white
    // in the light theme, the dark page's colour in the dark one (framework_plan.md, Section 165.4, item 6).
    function backdropOf(el) {
        const dark = typeof document !== "undefined" && document.documentElement?.dataset?.theme === "dark";
        let r = dark ? 32 : 255, g = dark ? 32 : 255, b = dark ? 32 : 255;  // #202020, SolidBackgroundFillColorBase
        if (typeof getComputedStyle !== "function" || !el || !el.parentElement) return `rgb(${r}, ${g}, ${b})`;
        const layers = [];
        for (let e = el.parentElement; e && e.nodeType === 1; e = e.parentElement) layers.push(getComputedStyle(e).backgroundColor);
        for (let i = layers.length - 1; i >= 0; i--) {
            const c = parseColour(layers[i]);
            if (!c || !(c[3] > 0)) continue;
            r = c[0] * c[3] + r * (1 - c[3]);
            g = c[1] * c[3] + g * (1 - c[3]);
            b = c[2] * c[3] + b * (1 - c[3]);
        }
        return `rgb(${Math.round(r)}, ${Math.round(g)}, ${Math.round(b)})`;
    }

    // A computed colour as [r, g, b, alpha] with r, g, b from 0 to 255: "rgb(...)", "rgba(...)" or "color(srgb ...)".
    function parseColour(s) {
        let m = /^rgba?\(([^)]*)\)/.exec(s || "");
        if (m) {
            const p = m[1].split(/[\s,/]+/).filter(Boolean).map(Number);
            return p.length >= 3 ? [p[0], p[1], p[2], p.length > 3 ? p[3] : 1] : null;
        }
        m = /^color\(srgb\s+([^)]*)\)/.exec(s || "");
        if (m) {
            const p = m[1].split(/[\s/]+/).filter(Boolean).map(Number);
            return p.length >= 3 ? [255 * p[0], 255 * p[1], 255 * p[2], p.length > 3 ? p[3] : 1] : null;
        }
        return null;
    }

    globalThis.ScmDisplay = {
        REDRAW_CHOICES, GL_CHOICES, THEME_CHOICES,
        get settings() { return settings; },
        set(patch) {
            const next = valid({...settings, ...patch});
            try { store?.setItem(KEY, JSON.stringify(next)); } catch { /* a private window keeps it for the page */ }
            update(next);
        },
        onChange(fn) { listeners.push(fn); },
        // the canvas pixels per CSS pixel: the display's density, or 1 in low-power drawing
        pixelRatio() {
            const native = globalThis.devicePixelRatio || 1;
            return settings.lowPower ? Math.min(1, native) : native;
        },
        // the display's own density, at which a plot's margins are drawn while its plot area takes pixelRatio()
        // (plot.js, the tiles; framework_plan.md, Section 153)
        screenRatio() {
            return globalThis.devicePixelRatio || 1;
        },
        backdropOf, scheduler,
        // A promise that resolves after the next drawing of any of the page's schedulers, or after timeoutMs when none
        // comes (a page that drew nothing for the change).
        nextDraw(timeoutMs = 400) {
            return new Promise(resolve => {
                let done = false;
                const finish = () => { if (!done) { done = true; resolve(); } };
                drawWaiters.push(finish);
                setTimeout(finish, timeoutMs);
            });
        },
    };
})();
