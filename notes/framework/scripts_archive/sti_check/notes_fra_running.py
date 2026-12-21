# The STI's levels refused after any FRA run (reported by the user): plan Section 106.10 gains a paragraph before
# "What is left", and interfaces.md's sti "measure" row names the phases that refuse. Run from the repository root.
import pathlib

PARA = (
    "**A run that has ended no longer refuses the levels.** The FRA's phase stays at complete, cancelled or failed from\n"
    "a run's end until the next run starts (interfaces.md, Section 8, `fra_status`); only a gateway that has seen no run,\n"
    "or has lost its engine, reads idle. Measure speech and Measure noise refused every phase but idle, so after any FRA\n"
    "run, with nothing running, they answered \"An FRA run is going: measure the levels before or after it.\", as the user\n"
    "found. They now refuse only while a run goes on, aligning, measuring or analyzing, which is how the Sweeps page, the\n"
    "Impedance page and the generator already count a run (`fra_running` in `gateway/src/fra.cpp`). The end phase stays,\n"
    "since the FRA page reads it: \"complete\" shows the run's end, and a partial result of a run that has ended is marked\n"
    "\"incomplete\" rather than \"measuring\". `sti_check` polls each of the seven phases and asks for the speech level:\n"
    "refused for the run in the three, and in the other four refused only for the check's want of an input stream.\n"
    "\n")
edits = {
    "notes/framework/framework_plan.md": [
        ("impulse response does not see either, while STIPA records them in one signal.\n\n**What is left.**",
         "impulse response does not see either, while STIPA records them in one signal.\n\n" + PARA + "**What is left.**"),
    ],
    "notes/framework/interfaces.md": [
        ("for 0.25 s plus `measure_s`, refused while an FRA run goes or another measurement is under way;",
         "for 0.25 s plus `measure_s`, refused while an FRA run goes (aligning, measuring or analyzing; a run that has "
         "ended, complete, cancelled or failed, does not refuse) or another measurement is under way;"),
    ],
}
for name, pairs in edits.items():
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "written")
