r"""Every page's channel lists honouring the active list, as built (framework_plan.md, Sections 145.12, 145.13 and
145.17): interfaces.md Section 41.9's paragraph on the active channels elsewhere, and preset_file_format.md Section
6.1's report line for an item that names an inactive input. Paragraph edits (the paragraph found by its text, wrapped
again); idempotent; the files keep their line endings.

Usage: python notes_correlation_active_lists.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

IF = "notes/framework/interfaces.md"
PF = "notes/framework/preset_file_format.md"
P = [
    (IF, "its Cross-spectrum box offers off, the real part, the real part with its sign and the magnitude, without a lag "
         "plot or a delay line (Section 30.1).",
     "its Cross-spectrum box offers off, the real part, the real part with its sign and the magnitude, without a lag "
     "plot or a delay line (Section 30.1). Every page's lists of an input offer the active inputs alone, an input in "
     "use that the list leaves out kept as an option marked \"(not active)\" (framework_plan.md, Section 145.13), each "
     "built again when what it offers changes: the main page's trigger, spectrogram and cross pair (the spectrogram's "
     "Ch button stepping through the channels offered), the lock-in's channels A and B, the PLLs', the fast "
     "demodulators' and the offset probe's, lists now in place of number fields up to 32 (Section 145.17), the FRA's "
     "and the Sweeps' response and reference, the Impedance page's U1 and U2, a new meter's and trace's channel, each "
     "panel's channel and the histogram's (All channels: the active ones), the X-Y window's X and Y, the Filters page's "
     "channel, the calibration's reference input, and the generator's pass-through and modulation inputs; "
     "`ScmSettings.activeInputs(n)` gives the active inputs of the last state. The outputs' lists keep every output: "
     "the active outputs decide only the correlation page's output pairs."),
    (PF, "set, after the streams, for the device the preset names when it is the one open (framework_plan.md, Section "
         "145.13).",
     "set, after the streams, for the device the preset names when it is the one open (framework_plan.md, Section "
     "145.13). An item of a section loaded that names an input the list leaves out (the trigger's, the spectrogram's, "
     "the cross pair's, the lock-in's demodulators', PLLs' and fast demodulators', the meters' panels' and traces', the "
     "FRA's, the Sweeps' and the Impedance page's) is set as the file has it and named in the report as not active; its "
     "page marks it (not active)."),
]


def apply(root):
    root = Path(root)
    cache = {}
    done = already = 0
    for path, old, new in P:
        if path not in cache:
            raw = (root / path).read_bytes().decode("utf-8")
            cache[path] = [raw.replace("\r\n", "\n"), "\r\n" in raw]
        paras = cache[path][0].split("\n\n")
        joined = [" ".join(x.split("\n")) for x in paras]
        if sum(new in j for j in joined) == 1:
            already += 1
            continue
        hits = [i for i, j in enumerate(joined) if old in j]
        if len(hits) != 1:
            raise SystemExit(f"{path}: the paragraph's text is in {len(hits)} paragraphs: {old[:70]!r}")
        paras[hits[0]] = wrap_md(joined[hits[0]].replace(old, new))
        cache[path][0] = "\n\n".join(paras)
        done += 1
    for path, (text, crlf) in cache.items():
        (root / path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"{done} edits made, {already} found made already")


if __name__ == "__main__":
    apply(sys.argv[1])
