"""Finding 5 of fra_impulse_review.md: command 73 mapped a sequence order outside 10 to 17 to 0 (and truncated a fraction),
so orders the page offered (4 to 9, 18 to 20) were refused with "Sequence order: 4 to 20.". The command now passes any
whole order through; the run takes 4 to 19 (one period must fit the impulse result of 524,288 frames, which order 20
never does) and 5 to 19 for the MLS (order 4 gives 15 samples, one fewer than the gateway's gate takes); the page's
field follows (19 at most, 5 at least for the MLS). Edits engine_main.cpp, fra_run.cpp, dsp_checks.cpp, fra.html,
fra.js, fra_page_check.js, interfaces.md Section 13 and the plan's table of Section 83.6.
Usage: python fix_finding5_sequence_order.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, len(pairs), "edits")


edit("engine/apps/engine_main.cpp", [
    ("                // Command 73 maps orders outside 10..17 to zero before prepare_sweep checks 4..20.\n"
     "                // The ring and result capacities impose separate limits on the period in frames.\n"
     "                const auto order = r->args[7] >= 10 && r->args[7] <= 17 ? static_cast<uint32_t>(r->args[7]) : 0u;\n",
     "                // The sequence order goes to the run as given when it is a whole number, and the run checks it against\n"
     "                // its range, the rings and the impulse result (prepare_sweep); a fraction, or a number beyond any order,\n"
     "                // becomes 0, which the run refuses by name (fra_impulse_review.md, finding 5)\n"
     "                const double order_arg = r->args[7];\n"
     "                const auto order = std::isfinite(order_arg) && order_arg == std::floor(order_arg) && order_arg >= 0.0 &&\n"
     "                                           order_arg <= 31.0\n"
     "                                       ? static_cast<uint32_t>(order_arg)\n"
     "                                       : 0u;\n"),
])

edit("engine/src/fra_run.cpp", [
    ("    // 4 to 20: the periodic noise's table needs 16 samples, the MLS taps reach order 20; the period must fit the\n"
     "    // impulse result, which holds one period (checked below)\n"
     "    if (periodic && (cfg.order < 4 || cfg.order > 20)) return fit(\"Sequence order: 4 to 20.\");\n",
     "    // 4 to 19: the periodic noise's table needs 16 samples, and one period must fit the impulse result of 524288\n"
     "    // frames, which order 20 never does (the period against the rings is checked below). An MLS of order 4 has 15\n"
     "    // samples, one fewer than the gateway's gate takes, so the MLS starts at 5 (fra_impulse_review.md, finding 5).\n"
     "    if (periodic && (cfg.order < 4 || cfg.order > 19)) return fit(\"Sequence order: 4 to 19.\");\n"
     "    if (periodic && cfg.excitation == 4 && cfg.order < 5) return fit(\"MLS order: 5 to 19.\");\n"),
])

edit("engine/diagnostics/dsp_checks.cpp", [
    ("    c = swept; c.excitation = 4; c.order = 3; add(\"MLS of order 3\", c, \"Sequence order: 4 to 20.\");\n",
     "    c = swept; c.excitation = 4; c.order = 3; add(\"MLS of order 3\", c, \"Sequence order: 4 to 19.\");\n"
     "    // fra_impulse_review.md, finding 5: order 20 never fits the impulse result; an MLS of order 4 is shorter than the gate\n"
     "    c = swept; c.excitation = 2; c.order = 20; add(\"periodic white noise of order 20\", c, \"Sequence order: 4 to 19.\");\n"
     "    c = swept; c.excitation = 4; c.order = 4; add(\"MLS of order 4\", c, \"MLS order: 5 to 19.\");\n"),
])

edit("frontend/web/fra.html", [
    ('<input id="fra-order" type="number" min="4" max="20" value="15"',
     '<input id="fra-order" type="number" min="4" max="19" value="15"'),
])

edit("frontend/web/fra.js", [
    ("    const periodic = !external && Number(el(\"excitation\").value) >= 2;\n"
     "    const fs = deviceState?.fra_settings || {};\n",
     "    const periodic = !external && Number(el(\"excitation\").value) >= 2;\n"
     "    // the MLS from order 5: its order 4 has 15 samples, fewer than the gate's 16 (fra_impulse_review.md, finding 5)\n"
     "    el(\"order\").min = Number(el(\"excitation\").value) === 4 ? \"5\" : \"4\";\n"
     "    const fs = deviceState?.fra_settings || {};\n"),
])

edit("frontend/checks/fra_page_check.js", [
    ("        // every Sequence order the field takes, 4 to 20 (plan Section 83.6)\n"
     "        checkText(\"run length: 1 period of order 20, 2 x 1048576 / 48000 = 43.69 s\", runLength(1, 20, 2),\n"
     "                  \"The run as set lasts about 43.7 s (one lead-in period and the periods averaged)\");\n",
     "        // every Sequence order the field takes, 4 to 19 (plan Section 83.6; fra_impulse_review.md, finding 5)\n"
     "        checkText(\"run length: 1 period of order 19, 2 x 524288 / 48000 = 21.85 s\", runLength(1, 19, 2),\n"
     "                  \"The run as set lasts about 21.8 s (one lead-in period and the periods averaged)\");\n"
     "        check(\"Sequence order: up to 19, one period inside the impulse result\", Number($(\"order\").max), 19, 0);\n"
     "        runLength(1, 15, 4);\n"
     "        check(\"Sequence order: the MLS from 5, its order 4 being shorter than the gate\", Number($(\"order\").min), 5, 0);\n"
     "        runLength(1, 15, 2);\n"
     "        check(\"Sequence order: the periodic noises from 4\", Number($(\"order\").min), 4, 0);\n"),
])

edit("notes/framework/interfaces.md", [
    ("where $m$ is the order (4 to 20, the period at most the impulse result's 524288 frames)",
     "where $m$ is the order (4 to 19, 5 to 19 for the MLS: one period fits the impulse result's 524288 frames and holds "
     "at least the gate's 16 samples; command 73 passes any whole number to the run, which refuses one outside these by "
     "name; fra_impulse_review.md, finding 5)"),
])

edit("notes/framework/framework_plan.md", [
    ("| FRA | Sequence order | 10 to 17 | 4 to 20 | the noise table's 16 samples, the MLS taps; the period inside the impulse result |",
     "| FRA | Sequence order | 10 to 17 | 4 to 20 | the noise table's 16 samples, the MLS taps; the period inside the impulse "
     "result. Later 4 to 19 and 5 to 19 for the MLS, since order 20 never fits the impulse result and an MLS of order 4 is "
     "shorter than the gate; command 73 had kept 10 to 17 and now passes the order through (fra_impulse_review.md, finding 5) |"),
])
