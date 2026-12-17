"""The notes of the delay shared by the Sweeps page: framework_plan.md's Section 89.7 (section89_7.md, beside this script)
after Section 89.6, and in interfaces.md code 77's kind 2, code 97's bit 21 (its row and its paragraph), a paragraph in
Section 13.5 and one in Section 26.3. Run from the repository's root."""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path}: expected one {old[:70]!r}, found {n}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


section = (HERE / "section89_7.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
edit("notes/framework/framework_plan.md", [(
    "- Not tried live: a run with the engine on a device, and the page in a browser; the Linux build.\n",
    "- Not tried live: a run with the engine on a device, and the page in a browser; the Linux build.\n\n" + section + "\n")])

edit("notes/framework/interfaces.md", [
    ("| 77 | `GEN_REFERENCE` | none (the engine's output) | `iargs[0]`: 0 a tone, 1 a source slot; `iargs[1]`: its number |",
     "| 77 | `GEN_REFERENCE` | none (the engine's output) | `iargs[0]`: 0 a tone, 1 a source slot, 2 the generator's last "
     "applied change (`results[0]` only; framework_plan.md, Section 89.7); `iargs[1]`: its number |"),
    ("+ 1048576 × the input (0 raw, 1 filtered); `iargs[3]` the reference tone",
     "+ 1048576 × the input (0 raw, 1 filtered) + 2097152 to read the reference tone by the FRA's delay kept in place of "
     "$\\Delta$ (Section 13.5); `iargs[3]` the reference tone"),
    ("`iargs[2]` holds the mask in bits 0 to 15 (inputs 0 to 15), the window in bits 16 to 19 and the input from bit 20 on.",
     "`iargs[2]` holds the mask in bits 0 to 15 (inputs 0 to 15), the window in bits 16 to 19, the input in bit 20, and in\n"
     "bit 21 a request to read the reference tone by the FRA's delay kept for the streams open now in place of $\\Delta$\n"
     "(Section 13.5; refused with \"no delay kept: align first\" when none is kept); a higher bit is refused as an unknown\n"
     "input."),
    ("The FRA page keeps the pilot's length of code 79 as `align_s` (s, default 1) in `fra_settings`, and a preset saves it\n"
     "with the FRA's other fields (preset_file_format.md, Section 7.7).",
     "The FRA page keeps the pilot's length of code 79 as `align_s` (s, default 1) in `fra_settings`, and a preset saves it\n"
     "with the FRA's other fields (preset_file_format.md, Section 7.7).\n\n"
     "**The Sweeps page shares the delay** (framework_plan.md, Section 89.7). The gateway accepts align and forget from a\n"
     "page that shows the `sweep` view as from one that shows `fra`, sends `fra_align` and the `fra_status` of an alignment\n"
     "to the `sweep` view as well, gives a page that adds that view the delay kept, and reads the FRA's status while a page\n"
     "shows it. The Sweeps page's Align time is the same `align_s`. The sweeper itself uses the delay kept (Section 26.3)."),
    ("For each step the runner sets the stimulus, waits the settling time the user sets (0 s or more), takes the block of\n"
     "the dwell's length from the input (raw or filtered, as chosen), and measures it:",
     "**The delay shared with the FRA** (framework_plan.md, Section 89.7; Section 13.5). At its start the runner reads the\n"
     "delay the engine keeps (code 79). Without one and without a reference input it aligns first with code 79: a pilot of\n"
     "the FRA's `align_s` at the sweep's highest level on its outputs, found on its response input, on the input it reads;\n"
     "it follows the alignment with code 72 and fails the sweep with its cause when it fails. With a reference input it\n"
     "never aligns. With a delay $\\ell$ kept, each step's block starts Settle after the stimulus reaches the input, at\n"
     "$n_c + \\mathrm{round}(\\ell)$ input frames, $n_c$ the output index of the stimulus's change read with code 77 (tone 0's\n"
     "phase reference, or for two tones the generator's last applied change), and code 97 reads the tone's phase by\n"
     "$\\ell$ (bit 21). Without one the block starts Settle after the input written when the stimulus's command returned,\n"
     "and the phase is read by $\\Delta$, as before. An engine that does not answer code 79 leaves the sweep as before.\n\n"
     "For each step the runner sets the stimulus, waits the settling time the user sets (0 s or more), takes the block of\n"
     "the dwell's length from the input (raw or filtered, as chosen), and measures it:"),
])
