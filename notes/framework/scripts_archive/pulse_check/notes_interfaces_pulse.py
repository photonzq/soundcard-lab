# interfaces.md and preset_file_format.md for plan Section 126.7: code 40's duty no longer read as 0.5 when 0 but
# refused outside 0 to 1 with its reason; the source message's and the state's pulse_width and pulse_unit; Table 9's
# wave fields. Each edit a function of the text. Run from the repository root.
import pathlib

EDITS = {
    "notes/framework/interfaces.md": [
        ("`args[2]` duty (0 means 0.5)",
         "`args[2]` duty, strictly between 0 and 1, refused otherwise with \"duty not between 0 and 100 %\" "
         "(framework_plan.md, Section 126.7; 0 was once read as 0.5)"),
        ("the state carries it only while it is set), `channels`",
         "the state carries it only while it is set), `pulse_width` and `pulse_unit` (a square set by its width, "
         "framework_plan.md, Section 126.7: the width in output samples, `pulse_unit` `samples`, or in microseconds, "
         "`us`; 0 for none. While it is set the gateway gives the square, sub-kind 0, the duty $d = w f / f_s$ or "
         "$w \\cdot 10^{-6} f$ at every message, a change of the frequency alone included, and refuses a width not "
         "shorter than the period with \"pulse width refused: not shorter than the period\", sending nothing; other "
         "shapes take `duty` as given. The state carries both only while a width is set), `channels`"),
    ],
    "notes/framework/preset_file_format.md": [
        ("`wave`: `freq`, `duty`;",
         "`wave`: `freq`, `duty`, and `pulse_width` with `pulse_unit` (`\"samples\"` or `\"us\"`) for a square set by "
         "its width (framework_plan.md, Section 126.7), saved only while set;"),
    ],
}

if __name__ == "__main__":
    for name, pairs in EDITS.items():
        p = pathlib.Path(name)
        s = p.read_text(encoding="utf-8")
        for old, new in pairs:
            n = s.count(old)
            if n != 1:
                raise SystemExit(f"{name}: expected one match, found {n}: {old[:70]!r}")
            s = s.replace(old, new)
        p.write_text(s, encoding="utf-8", newline="")
        print(name, "written")
