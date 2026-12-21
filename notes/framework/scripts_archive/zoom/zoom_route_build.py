"""Plan Sections 99.17 and 99.18, the build: the zoom window at the gateway's route /zoom; the main page's and the
Lock-in page's openers as links (a plain left click opens the window of 1200 by 820 pixels as before, the link's other
uses stay); the window's kept values copied once from the old address. Anchored edits; each anchor must occur once.
Run from the repository's root on the commit before the build."""
from pathlib import Path


def patch(path, edits):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")
    print("patched", path)


# ---- the gateway: the route ---------------------------------------------------------------------------------------------
patch("gateway/src/zoom.cpp", [
    ("void zoom_init() {\n    store_default(\"zoom\", \"zoom\");\n}\n",
     "// The window's page at a route of its own (plan Section 99.17; interfaces.md, Section 40.5): zoomspectrum.html at\n"
     "// /zoom, with a validator as the other pages (http_send_file); /static/zoomspectrum.html stays served as every file of\n"
     "// the pages' folder is.\n"
     "static int r_zoom_page(mg_connection* c, void*) {\n"
     "    http_send_file(c, web_dir() + \"/zoomspectrum.html\", \"Cache-Control: no-cache\\r\\n\");\n"
     "    return 200;\n"
     "}\n\n"
     "void zoom_init() {\n    store_default(\"zoom\", \"zoom\");\n    server_route(\"/zoom$\", r_zoom_page);\n}\n"),
])

# ---- the main page: the link ---------------------------------------------------------------------------------------------
patch("frontend/web/index.html", [
    ('<button type="button" id="spec-zoom" class="small" title="Opens the zoom spectrum in a window of its own: a narrow band '
     'around the centre of a lock-in demodulator, finely resolved; the frequency under this spectrum\'s cursor can be its '
     'centre">Zoom</button>',
     '<a id="spec-zoom" class="small" href="/zoom" target="scm-zoom" title="Opens the zoom spectrum in a window of its own: '
     'a narrow band around the centre of a lock-in demodulator, finely resolved; the frequency under this spectrum\'s '
     'cursor can be its centre. Its address is /zoom">Zoom</a>'),
])
patch("frontend/web/app.js", [
    ("// The spectrum's Zoom opens /static/zoomspectrum.html in the window named scm-zoom (the Lock-in page's Zoom opens the same\n"
     "// window with a demodulator chosen). That window has a connection of its own;",
     "// The spectrum's Zoom, a link to /zoom (plan Section 99.17), opens the window named scm-zoom; a plain left click opens it\n"
     "// as a window of 1200 by 820 pixels, and the link's other uses (a middle click, Ctrl or Shift and a click, the address\n"
     "// copied) stay (the Lock-in page's Zoom spectrum opens the same window with a demodulator chosen). That window has a\n"
     "// connection of its own;"),
    ("$(\"spec-zoom\").addEventListener(\"click\", () => {\n"
     "    const w = typeof window.open === \"function\" ?\n"
     "        window.open(\"/static/zoomspectrum.html\", \"scm-zoom\", \"popup,width=1200,height=820\") : null;\n"
     "    if (w && w.focus) w.focus();\n"
     "});\n",
     "$(\"spec-zoom\").addEventListener(\"click\", ev => openZoom(ev, \"/zoom\"));\n"
     "// A plain left click on a link to the zoom window: the window of 1200 by 820 pixels, as the buttons opened it; where the\n"
     "// browser refuses the pop-up, the link opens as a link.\n"
     "function openZoom(ev, url) {\n"
     "    ev = ev || {};\n"
     "    if ((ev.button ?? 0) !== 0 || ev.ctrlKey || ev.shiftKey || ev.metaKey || ev.altKey) return;\n"
     "    const w = typeof window.open === \"function\" ? window.open(url, \"scm-zoom\", \"popup,width=1200,height=820\") : null;\n"
     "    if (!w) return;\n"
     "    if (ev.preventDefault) ev.preventDefault();\n"
     "    if (w.focus) w.focus();\n"
     "}\n"),
])

# ---- the Lock-in page: the link, its address following the demodulator ---------------------------------------------------
patch("frontend/web/lockin.html", [
    ('<div class="buttons li-row2"><button type="button" id="li-zoom" title="Opens the zoom spectrum in a window of its own '
     'with the selected demodulator chosen: a narrow band around its centre, finely resolved">Zoom spectrum</button></div>',
     '<div class="buttons li-row2"><a id="li-zoom" href="/zoom?demod=0" target="scm-zoom" title="Opens the zoom spectrum '
     'in a window of its own with the selected demodulator chosen: a narrow band around its centre, finely resolved. Its '
     'address is /zoom">Zoom spectrum</a></div>'),
])
patch("frontend/web/lockin.js", [
    ("// The zoom spectrum window with the selected demodulator chosen (framework_plan.md, Section 99.11; interfaces.md,\n"
     "// Section 40.5): the main page's spectrum heading opens the same window, named scm-zoom.\n"
     "$(\"li-zoom\").addEventListener(\"click\", () => {\n"
     "    const w = typeof window.open === \"function\" ?\n"
     "        window.open(`/static/zoomspectrum.html?demod=${demodIndex()}`, \"scm-zoom\", \"popup,width=1200,height=820\") : null;\n"
     "    if (w && w.focus) w.focus();\n"
     "});\n",
     "// The zoom spectrum window with the selected demodulator chosen (framework_plan.md, Sections 99.11 and 99.17;\n"
     "// interfaces.md, Section 40.5): a link to /zoom?demod=J, its address following the demodulator selected, so that a\n"
     "// middle click, a copied address or a bookmark names it too; a plain left click opens the window of 1200 by 820 pixels\n"
     "// named scm-zoom, which the main page's spectrum heading opens as well.\n"
     "const zoomUrl = () => `/zoom?demod=${demodIndex()}`;\n"
     "function showZoomLink() {\n"
     "    const url = zoomUrl();\n"
     "    if ($(\"li-zoom\").getAttribute(\"href\") !== url) $(\"li-zoom\").setAttribute(\"href\", url);\n"
     "}\n"
     "$(\"li-zoom\").addEventListener(\"click\", (ev = {}) => {\n"
     "    showZoomLink();\n"
     "    if ((ev.button ?? 0) !== 0 || ev.ctrlKey || ev.shiftKey || ev.metaKey || ev.altKey) return;\n"
     "    const w = typeof window.open === \"function\" ? window.open(zoomUrl(), \"scm-zoom\", \"popup,width=1200,height=820\") : null;\n"
     "    if (!w) return;  // the pop-up refused: the link opens as a link\n"
     "    if (ev.preventDefault) ev.preventDefault();\n"
     "    if (w.focus) w.focus();\n"
     "});\n"
     "$(\"li-demod\").addEventListener(\"change\", showZoomLink);\n"
     "showZoomLink();\n"),
])

# ---- the window: its kept values carried over from the old address --------------------------------------------------------
patch("frontend/web/zoomspectrum.js", [
    ("const FOLD_KEY = v => \"scm-ui:/static/zoomspectrum.html:minimized-\" + v;\n",
     "const PAGE_PATH = location.pathname.replace(/\\/+$/, \"\") || \"/\";  // as header.js and units.js key the kept values\n"
     "const FOLD_KEY = v => \"scm-ui:\" + PAGE_PATH + \":minimized-\" + v;\n"
     "// The window at /zoom (plan Section 99.17): the values kept under its old address, /static/zoomspectrum.html, copied\n"
     "// once to the new one where it has none, before they are read: splitter.js and header.js load after this script, and\n"
     "// units.js reads its kept unit only when this script attaches the unit list below.\n"
     "(function carryKeptValues() {\n"
     "    const OLD = \"scm-ui:/static/zoomspectrum.html:\", NEW = \"scm-ui:\" + PAGE_PATH + \":\";\n"
     "    if (NEW === OLD) return;\n"
     "    try {\n"
     "        const keys = [];\n"
     "        for (let i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i));\n"
     "        for (const k of keys)\n"
     "            if (k && k.startsWith(OLD) && localStorage.getItem(NEW + k.slice(OLD.length)) === null)\n"
     "                localStorage.setItem(NEW + k.slice(OLD.length), localStorage.getItem(k));\n"
     "    } catch (_) { /* no storage: nothing kept */ }\n"
     "})();\n"),
    ("// The zoom spectrum window (framework_plan.md, Section 99, as decided in 99.9 and 99.11; notes/framework/interfaces.md,\n"
     "// Section 40.5). The main page's spectrum heading (Zoom) and the Lock-in page's demodulator panel (Zoom, with that\n"
     "// demodulator chosen) open this page in the window named scm-zoom. It has a connection of its own to the gateway: it\n",
     "// The zoom spectrum window (framework_plan.md, Section 99, as decided in 99.9, 99.11 and 99.17; notes/framework/\n"
     "// interfaces.md, Section 40.5), served at /zoom. The main page's spectrum heading (Zoom) and the Lock-in page's\n"
     "// demodulator panel (Zoom spectrum, with that demodulator chosen) link to it and open it in the window named\n"
     "// scm-zoom. It has a connection of its own to the gateway: it\n"),
])
