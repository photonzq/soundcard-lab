"""The lock-in's overload flag held for a time after the last clipped sample, as the user decided: 7 tau for the
first-order sections; for the synchronous mean, its length T plus the means' K (D - 1) / fs, after which a clipped
sample has left the output. engine/src/lockin.h and lockin.cpp. Run once; it stops at the first anchor that is not
found exactly once.

    python overload_hold.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "engine" / "src"


def patch(name, pairs):
    p = ROOT / name
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


patch("lockin.h", [
    ("    bool overload;            // an input sample reached |x| >= 0.999 since the filter last started (set, restart)",
     "    bool overload;            // an input sample reached |x| >= 0.999 within the hold before the latest output\n"
     "    uint64_t overload_last;   // 1 + the capture index of the last such sample, 0 for none since the filter started\n"
     "    double overload_hold;     // frames the flag holds after it: 7 tau for sections, T + K (D - 1) for the mean"),
])
patch("lockin.cpp", [
    ("    d->overload = false;\n", "    d->overload = false;\n    d->overload_last = 0;\n"),
    ("            if (std::fabs(x) >= 0.999) d->overload = true;",
     "            if (std::fabs(x) >= 0.999) d->overload_last = idx + 1;"),
    ("                if (std::fabs(fr[c->b]) >= 0.999) d->overload = true;",
     "                if (std::fabs(fr[c->b]) >= 0.999) d->overload_last = idx + 1;"),
    ("                d->out_index = idx;\n            }",
     "                d->out_index = idx;\n"
     "                // overload: a clipped sample within the hold before this output (the filter still carries it)\n"
     "                d->overload = d->overload_last != 0 &&\n"
     "                              static_cast<double>(idx + 1 - d->overload_last) < d->overload_hold;\n"
     "            }"),
    ("    d->enbw = e;\n    d->settle_s = st;\n    d->settle_frames = st * k->fs;\n",
     "    d->enbw = e;\n    d->settle_s = st;\n    d->settle_frames = st * k->fs;\n"
     "    // the overload flag's hold after the last clipped sample (the user's choice): 7 time constants of the sections,\n"
     "    // when 0.09 % (one section) to 8.2 % (four) of that sample's effect is still to come; for the synchronous mean\n"
     "    // its length and the means', after which the sample has left the output\n"
     "    d->overload_hold = d->cfg.poles > 0 ? 7.0 * d->cfg.tau * k->fs\n"
     "                                        : static_cast<double>(d->L) + k->K * (k->D - 1.0);\n"),
])
print("done")
