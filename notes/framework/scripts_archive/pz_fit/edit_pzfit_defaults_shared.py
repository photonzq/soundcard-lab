"""The edits of files that other sessions also change, for the curve fit's new defaults and stable poles
(framework_plan.md, Sections 118.5 and 120): the floor 3e-3, the delay fitted from three starts, and the setting
"stable", true by default. Each edit is a function of a file's text, so that the commit applies the same edits to the
committed versions; run alone, it applies them to the working files.

  gateway/src/preset.cpp            the FRA preset's fit keys gain "stable"
  gateway/checks/preset_check.cpp   the store's fit defaults as the check expects them
  notes/framework/interfaces.md     Section 13.8: the settings' defaults, "stable", the starts, Refine, the kept form
  notes/framework/preset_file_format.md   Section 7.7: the fit's keys

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/edit_pzfit_defaults_shared.py
"""
from pathlib import Path


def replace_once(text, old, new):
    assert text.count(old) == 1, old[:80]
    return text.replace(old, new)


def edit_preset_cpp(t):
    return replace_once(
        t,
        '''                {"mode", "poles", "zeros", "test", "k", "s0", "weights", "floor", "delay_mode", "delay"}, "fit");''',
        '''                {"mode", "poles", "zeros", "test", "k", "s0", "weights", "floor", "delay_mode", "delay", "stable"},
                "fit");''')


def edit_preset_check(t):
    return replace_once(
        t,
        '''               R"({"mode":"fixed","poles":6,"zeros":20,"test":"chi2","k":2.5,"s0":2.0,"weights":"snr","floor":0.0,)"
               R"("delay_mode":"none","delay":0.0})");''',
        '''               R"({"mode":"fixed","poles":6,"zeros":20,"test":"chi2","k":2.5,"s0":2.0,"weights":"snr","floor":0.003,)"
               R"("delay_mode":"fitted","delay":0.0,"stable":true})");''')


def edit_interfaces(t):
    t = replace_once(
        t,
        "| `floor` | Eq. 459's floor of a point's relative noise, 0 to 1 (0) |\n"
        "| `delay_mode` | `none` (the default), `entered` or `fitted` |\n",
        "| `floor` | Eq. 459's floor of a point's relative noise, 0 to 1 (0.003, plan Section 118.5) |\n"
        "| `delay_mode` | `none`, `entered` or `fitted` (the default): fitted from three starts, Eq. 460's slope over "
        "the region's top octave, over the octave below it, and 0, each a whole fit; the fit kept is a good one "
        "before one that is not, among the good ones the one with the fewest free roots, then the lower score, and "
        "among the others the lower score (plan Section 120) |\n")
    t = replace_once(
        t,
        "| `cancel` | Fixed Order: cancel the pole-zero pairs whose removal keeps the fit good (false) |\n",
        "| `cancel` | Fixed Order: cancel the pole-zero pairs whose removal keeps the fit good (false) |\n"
        "| `stable` | Hold the free poles in the left half-plane (true): a pole the reweighted fit puts on the right is "
        "moved to its mirror image, and the refinement keeps every free pole's real part at or below 0; false lets "
        "them lie on either side, where one on the right stands for response before $t = 0$ (plan Section 118.6) |\n")
    t = replace_once(
        t,
        "their numbers by Eq. 454 of the plan: no reweighted fit, no climb and no second start. `settings.fixed_poles` "
        "and\n",
        "their numbers by Eq. 454 of the plan: no reweighted fit, no climb and no second start; with `stable`, a start's "
        "poles\non the right are moved to their mirror images first. `settings.fixed_poles` and\n")
    t = replace_once(
        t,
        "| `steps` | Each fit made, `[poles, zeros, score]`: the climb, then the zeros reduced |\n",
        "| `steps` | Each fit made, `[poles, zeros, score]`: the climb, then the zeros reduced; with the delay fitted, "
        "those from each start in turn |\n")
    t = replace_once(
        t,
        "`{mode, poles, zeros, test, k, s0, weights, floor, delay_mode, delay}` with the defaults above\n",
        "`{mode, poles, zeros, test, k, s0, weights, floor, delay_mode, delay, stable}` with the defaults above\n")
    return t


def edit_preset_format(t):
    return replace_once(
        t,
        "`{mode, poles, zeros, test, k, s0, weights, floor, delay_mode, delay}`, `mode` `\"max\"` or `\"fixed\"`, `test` "
        "`\"chi2\"` or `\"hp\"`, `weights` `\"snr\"`, `\"uniform\"` or `\"relative\"`, `delay_mode` `\"none\"`, "
        "`\"entered\"` or `\"fitted\"` |",
        "`{mode, poles, zeros, test, k, s0, weights, floor, delay_mode, delay, stable}`, `mode` `\"max\"` or "
        "`\"fixed\"`, `test` `\"chi2\"` or `\"hp\"`, `weights` `\"snr\"`, `\"uniform\"` or `\"relative\"`, "
        "`delay_mode` `\"none\"`, `\"entered\"` or `\"fitted\"`, `stable` `true` or `false` (framework_plan.md, "
        "Section 120) |")


EDITS = {
    "gateway/src/preset.cpp": edit_preset_cpp,
    "gateway/checks/preset_check.cpp": edit_preset_check,
    "notes/framework/interfaces.md": edit_interfaces,
    "notes/framework/preset_file_format.md": edit_preset_format,
}


def edited(path, fn):
    raw = Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    return (new.replace("\n", "\r\n") if crlf else new).encode("utf-8")


def main():
    out = {path: edited(path, fn) for path, fn in EDITS.items()}
    for path, data in out.items():
        Path(path).write_bytes(data)
        print(f"{path}: written")


if __name__ == "__main__":
    main()
