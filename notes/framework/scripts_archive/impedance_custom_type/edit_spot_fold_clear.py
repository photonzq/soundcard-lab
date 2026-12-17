"""Impedance page, Spot reading (impedance_plan.md, Section 9.5; the user's request and choices): a button folds the
display down to its heading and opens it again (kept across reloads), and a button x clears the readings shown and
starts the lock-in's mean and spread of the spot's two demodulators again.

- engine: lockin_set_stats takes a mask of the demodulators whose statistics start again; code 65 takes it as
  iargs[1] (0: every demodulator, as before);
- gateway/src/impedance.cpp: the action spot_clear sends code 65 with the spot's two demodulators while the spot runs;
- frontend/web/impedance.html, .css, .js: the fold button before the heading's title, the clear button after Save spot
  CSV, the folded panel showing its heading only;
- checks: engine/diagnostics/dsp_checks.cpp (one demodulator's statistics started again, the other's kept),
  gateway/checks/impedance_check.cpp (spot_clear's command, none without the spot), frontend/checks/impedance_page_check.js
  (fold and open, clear).
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


edit("engine/src/lockin.h",
     "// The statistics window of every demodulator that is on (s; window <= 0 keeps it), keeping the newest outputs that\n"
     "// fit the new window, and, if `reset`, the statistics started again. The filters are not touched.\n"
     "void lockin_set_stats(LockinBank* k, double window, bool reset);\n",
     "// The statistics window of every demodulator that is on (s; window <= 0 keeps it), keeping the newest outputs that\n"
     "// fit the new window, and, if `reset`, the statistics started again of the demodulators in reset_mask (bit j:\n"
     "// demodulator j; impedance_plan.md, Section 9.5). The filters are not touched.\n"
     "void lockin_set_stats(LockinBank* k, double window, bool reset, uint32_t reset_mask = 0xFFu);\n")
edit("engine/src/lockin.cpp",
     "void lockin_set_stats(LockinBank* k, double window, bool reset) {\n",
     "void lockin_set_stats(LockinBank* k, double window, bool reset, uint32_t reset_mask) {\n")
edit("engine/src/lockin.cpp",
     "        if (reset) d->hpos = d->hcount = 0;\n    }\n}\n",
     "        if (reset && ((reset_mask >> j) & 1u)) d->hpos = d->hcount = 0;\n    }\n}\n")
edit("engine/apps/engine_main.cpp",
     "                lockin_set_stats(live_lockin(&live), window, reset);\n",
     "                // iargs[1]: the demodulators whose statistics start again, bit j demodulator j; 0: every one\n"
     "                const uint32_t mask = static_cast<uint32_t>(r->iargs[1] & 0xFF);\n"
     "                lockin_set_stats(live_lockin(&live), window, reset, mask ? mask : 0xFFu);\n")

edit("engine/diagnostics/dsp_checks.cpp",
     "static void check_lockin_stats() {\n",
     "// One demodulator's statistics started again, the other's kept (code 65's mask; impedance_plan.md, Section 9.5).\n"
     "static void check_lockin_stats_reset_one() {\n"
     "    std::printf(\"lock-in: statistics of one demodulator started again\\n\");\n"
     "    const double fs = kFs, f = 1000.0;\n"
     "    LockinBank k;\n"
     "    lockin_init(&k, fs, 1);\n"
     "    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms, window 1 s\n"
     "    c.ref = REF_OSCILLATOR;\n"
     "    c.freq = f;\n"
     "    lockin_set_demod(&k, 0, &c, nullptr, nullptr);\n"
     "    lockin_set_demod(&k, 1, &c, nullptr, nullptr);\n"
     "    lockin_set_rate(&k, 100.0);\n"
     "    const uint64_t n = static_cast<uint64_t>(2.0 * fs);\n"
     "    std::vector<float> x(n);\n"
     "    for (uint64_t i = 0; i < n; ++i) x[i] = static_cast<float>(0.2 * std::sin(2.0 * kPiD * f * static_cast<double>(i) / fs));\n"
     "    std::vector<LockinOutput> o(n / k.D + 16);\n"
     "    for (uint64_t i = 0; i < n; i += 480)\n"
     "        lockin_feed(&k, x.data() + i, i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));\n"
     "    check(\"2 s: both demodulators hold the 1 s window (outputs)\", k.d[0].hcount + k.d[1].hcount, 200, 0);\n"
     "    lockin_set_stats(&k, 0.0, true, 1u << 1);\n"
     "    check(\"demodulator 2's statistics started again (outputs)\", k.d[1].hcount, 0, 0);\n"
     "    check(\"demodulator 1's statistics kept (outputs)\", k.d[0].hcount, 100, 0);\n"
     "    lockin_free(&k);\n"
     "}\n\n"
     "static void check_lockin_stats() {\n")
edit("engine/diagnostics/dsp_checks.cpp",
     "    check_lockin_stats();\n    check_lockin_stats_settled();\n",
     "    check_lockin_stats();\n    check_lockin_stats_settled();\n    check_lockin_stats_reset_one();\n")

S = "gateway/src/impedance.cpp"
edit(S,
     "    } else if (act == \"spot_stop\") {\n        spot_stop(false);\n",
     "    } else if (act == \"spot_clear\") {\n"
     "        // the page cleared the spot readings it shows: the lock-in's mean and spread of the spot's two demodulators\n"
     "        // start again (code 65 with their mask; impedance_plan.md, Section 9.5); without the spot there is none\n"
     "        if (g_spot_on) {\n"
     "            CmdResult r = gw_cmd(CMD_LOCKIN_STATS, 0, {0.0}, {1, (1 << kSpotDemods[0]) | (1 << kSpotDemods[1])});\n"
     "            if (!cmd_ok(&r)) say(PN_SPOT, \"The lock-in's mean was not started again: \" + std::string(r.reply), \"error\");\n"
     "        }\n"
     "    } else if (act == \"spot_stop\") {\n        spot_stop(false);\n")

H = "frontend/web/impedance.html"
edit(H,
     '            <div class="plot-head"><h2>Spot reading</h2><span id="imp-spot-info" class="small value shrink"></span>\n',
     '            <div class="plot-head"><button id="imp-spot-fold" type="button" aria-expanded="true" title="Folds the spot '
     'reading down to its heading">&#x25BE;</button><h2>Spot reading</h2><span id="imp-spot-info" class="small value '
     'shrink"></span>\n')
edit(H,
     't on this page, with every quantity">Save spot CSV</button>\n',
     't on this page, with every quantity">Save spot CSV</button>\n'
     '                <button id="imp-spot-clear" type="button" aria-label="Clear the spot readings" title="Clears the '
     'readings shown and starts the lock-in\'s mean and spread of the spot again; the recording on disk stays">'
     '&#xD7;</button>\n')
edit("frontend/web/impedance.css",
     ".imp-main .imp-save { margin-top: 6px; }",
     "/* The Spot reading folded to its heading (impedance_plan.md, Section 9.5): its table and chart hidden. */\n"
     ".imp-spot.folded > :not(.plot-head) { display: none; }\n"
     ".imp-main .imp-save { margin-top: 6px; }")
edit("frontend/web/impedance.js",
     "$(\"spot-csv\").addEventListener(\"click\", async () => {\n",
     "// The Spot reading folds down to its heading and opens again, kept across reloads; x clears the readings shown (the\n"
     "// chart and this page's CSV of them) and starts the lock-in's mean and spread of the spot again; the recording on\n"
     "// disk stays (impedance_plan.md, Section 9.5).\n"
     "const SPOT_FOLD_KEY = \"scm:imp-spot-folded\";\n"
     "let spotFolded = false;\n"
     "try { spotFolded = localStorage.getItem(SPOT_FOLD_KEY) === \"1\"; } catch (_) {}\n"
     "function showSpotFold() {\n"
     "    setClass($(\"spot-panel\"), spotFolded ? \"panel imp-spot folded\" : \"panel imp-spot\");\n"
     "    const b = $(\"spot-fold\");\n"
     "    b.textContent = spotFolded ? \"\\u25B8\" : \"\\u25BE\";\n"
     "    b.setAttribute(\"aria-expanded\", spotFolded ? \"false\" : \"true\");\n"
     "    b.title = spotFolded ? \"Opens the spot reading: its table and chart\" : \"Folds the spot reading down to its heading\";\n"
     "    if (!spotFolded) requestDraw(\"strip\");\n"
     "}\n"
     "showSpotFold();\n"
     "$(\"spot-fold\").addEventListener(\"click\", () => {\n"
     "    spotFolded = !spotFolded;\n"
     "    try { localStorage.setItem(SPOT_FOLD_KEY, spotFolded ? \"1\" : \"0\"); } catch (_) {}\n"
     "    showSpotFold();\n"
     "});\n"
     "$(\"spot-clear\").addEventListener(\"click\", () => {\n"
     "    strip.length = 0;\n"
     "    requestDraw(\"strip\");\n"
     "    send({action: \"spot_clear\"});\n"
     "});\n"
     "$(\"spot-csv\").addEventListener(\"click\", async () => {\n")

K = "gateway/checks/impedance_check.cpp"
edit(K,
     "    check_int(\"the first run's settled frame at 4000 still kept (1 = kept)\", impedance_spot_frame_kept(4000) ? 1 : 0, 1);\n",
     "    check_int(\"the first run's settled frame at 4000 still kept (1 = kept)\", impedance_spot_frame_kept(4000) ? 1 : 0, 1);\n"
     "    // x on the Spot reading (impedance_plan.md, Section 9.5): code 65 starts the statistics of the spot's two\n"
     "    // demodulators again (iargs[1] the mask of 7 and 8, bits 6 and 7), and sends nothing without the spot\n"
     "    gw_set_command_hook(command_hook);\n"
     "    impedance_set_spot_on(true);\n"
     "    g_sent.clear();\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"spot_clear\"})\");\n"
     "    check_int(\"spot_clear with the spot on: one command\", static_cast<int64_t>(g_sent.size()), 1);\n"
     "    if (!g_sent.empty()) {\n"
     "        check_int(\"  code 65, the lock-in's statistics\", g_sent.back().code, CMD_LOCKIN_STATS);\n"
     "        check_int(\"  iargs[0] 1: started again\", g_sent.back().iargs.size() > 0 ? g_sent.back().iargs[0] : -1, 1);\n"
     "        check_int(\"  iargs[1]: demodulators 7 and 8 only (mask)\", g_sent.back().iargs.size() > 1 ? g_sent.back().iargs[1] : -1,\n"
     "                  (1 << 6) | (1 << 7));\n"
     "    }\n"
     "    impedance_set_spot_on(false);\n"
     "    g_sent.clear();\n"
     "    send(R\"({\"type\":\"impedance\",\"action\":\"spot_clear\"})\");\n"
     "    check_int(\"spot_clear without the spot: no command\", static_cast<int64_t>(g_sent.size()), 0);\n"
     "    gw_set_command_hook(nullptr);\n")

C = "frontend/checks/impedance_page_check.js"
edit(C,
     "check(\"saving: the button disabled without the lock-in's history on disk (1 = yes)\", $(\"spot-rec\").disabled ? 1 : 0, 1, 0);\n",
     "check(\"saving: the button disabled without the lock-in's history on disk (1 = yes)\", $(\"spot-rec\").disabled ? 1 : 0, 1, 0);\n"
     "// the Spot reading folds and opens; x clears its readings and asks the gateway to start the mean again (Section 9.5)\n"
     "check(\"Spot reading open at the start (1 = not folded, the button shows the down arrow)\",\n"
     "      !$(\"spot-panel\").className.includes(\"folded\") && $(\"spot-fold\").textContent === \"\\u25BE\" ? 1 : 0, 1, 0);\n"
     "$(\"spot-fold\").click();\n"
     "check(\"fold: folded to its heading (1 = class folded, the button shows the right arrow)\",\n"
     "      $(\"spot-panel\").className.includes(\"folded\") && $(\"spot-fold\").textContent === \"\\u25B8\" ? 1 : 0, 1, 0);\n"
     "$(\"spot-fold\").click();\n"
     "check(\"open again (1 = not folded)\", $(\"spot-panel\").className.includes(\"folded\") ? 0 : 1, 1, 0);\n"
     "deliver(spot());\n"
     "check(\"before x: the strip chart holds readings (1 = some)\", vm.runInContext(\"strip.length\", sandbox) > 0 ? 1 : 0, 1, 0);\n"
     "socket.sent.length = 0;\n"
     "$(\"spot-clear\").click();\n"
     "check(\"x: the strip chart emptied (readings)\", vm.runInContext(\"strip.length\", sandbox), 0, 0);\n"
     "checkText(\"x: the gateway asked to start the spot's mean again\", JSON.stringify(socket.sent.at(-1) || {}),\n"
     "          JSON.stringify({type: \"impedance\", action: \"spot_clear\"}));\n")


def main():
    if "spot_clear" in Path(S).read_text(encoding="utf-8"):
        raise SystemExit("the change is there already: nothing written")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = Path(path).read_bytes().decode("utf-8")
            texts[path] = [raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"]
        if texts[path][0].count(old) != 1:
            raise SystemExit(f"{path}: the text occurs {texts[path][0].count(old)} times, expected 1; nothing written:\n{old}")
        texts[path][0] = texts[path][0].replace(old, new)
    for path, (t, nl) in texts.items():
        Path(path).write_bytes(t.replace("\n", nl).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    main()
