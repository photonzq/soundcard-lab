"""Usability review 1.5: the feedback controller never steps the output when it is switched on. If the actuator's
present value lies outside the limits it does not act and reports that (flag 32); an amplitude limit above 1 FS peak
is refused. The page shows the state, resets the limits when the actuator changes and caps the amplitude fields.
Argument: the repository root."""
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


patch("engine/src/feedback.h", [
    ('''    uint32_t flags;    // 1 on, 2 acting, 4 held (no valid fast output), 8 at a limit, 16 no tone to act on''',
     '''    uint32_t flags;    // 1 on, 2 acting, 4 held (no valid fast output), 8 at a limit, 16 no tone to act on,
                       // 32 not started: the actuator's present value lies outside the limits (output = that value)'''),
])

patch("engine/src/feedback.cpp", [
    ('''        (cfg->actuator == ACT_AMPLITUDE && cfg->out_min < 0.0) ||''',
     '''        (cfg->actuator == ACT_AMPLITUDE && (cfg->out_min < 0.0 || cfg->out_max > 1.0)) ||'''),
    ('''    if (!c->started) {  // the actuator starts from the tone's present value
        c->u0 = c->cfg.actuator == ACT_AMPLITUDE ? src->amplitude
              : c->cfg.actuator == ACT_FREQUENCY ? q->freq[t] : 0.0;''',
     '''    if (!c->started) {  // the actuator starts from the tone's present value
        const double now = c->cfg.actuator == ACT_AMPLITUDE ? src->amplitude
                         : c->cfg.actuator == ACT_FREQUENCY ? q->freq[t] : 0.0;
        if (now < c->cfg.out_min || now > c->cfg.out_max) {
            // clamping would step the output at once: do not act, and say why; checked again at every block, so new
            // limits that hold the present value start the controller
            st.flags |= 32;
            st.output = now;
            ctl_publish(c, st);
            return;
        }
        c->u0 = now;'''),
])

patch("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp", [
    ('''        check("controller: off (flags 0)", static_cast<double>(st.flags), 0.0, 0.0);''',
     '''        check("controller: off (flags 0)", static_cast<double>(st.flags), 0.0, 0.0);
        // switched on with limits that do not hold the tone's present amplitude: it must not step the output
        const double a_now = g->src[src].amplitude;
        CtlConfig high = cc;
        high.out_min = 0.2;  // above the present amplitude (about 0.057)
        check("controller: limits above the present amplitude accepted (1 = yes)", ctl_set(ctl, &high) ? 1.0 : 0.0, 1.0,
              0.0);
        for (uint64_t n0 = 10 * kFs; n0 < 10 * kFs + 4800; n0 += 480) ctl_render(ctl, g, n0, 480);
        ctl_latest(ctl, &st, &got);
        check("controller: not started, the present value outside the limits (flag 32)",
              static_cast<double>(st.flags & 32u), 32.0, 0.0);
        check("controller: the amplitude unchanged (FS peak)", g->src[src].amplitude, a_now, 0.0);
        check("controller: the readout gives the present value (FS peak)", st.output, a_now, 1e-12);
        CtlConfig over = cc;
        over.out_max = 1.5;
        check("controller: an amplitude limit above 1 FS peak refused (1 = refused)", ctl_set(ctl, &over) ? 0.0 : 1.0,
              1.0, 0.0);
        ctl_set(ctl, &cc);  // limits 0 to 0.5 again: it starts
        ctl_render(ctl, g, 10 * kFs + 4800, 480);
        ctl_latest(ctl, &st, &got);
        check("controller: with limits that hold the present value it starts (flag 32 gone)",
              static_cast<double>(st.flags & 32u), 0.0, 0.0);'''),
])

patch("frontend/scm_client/lockin.py", [
    ('''            "no_tone": bool(flags & 16), "measured": r[1],''',
     '''            "no_tone": bool(flags & 16), "outside": bool(flags & 32), "measured": r[1],'''),
])
