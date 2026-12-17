"""Presets: two settings the format's checker and the spectrum section did not know yet.

- the impedance's `input_ohm` (U2's type Custom, impedance_plan.md Section 9.2): preset.cpp already saves and loads it
  (edit_custom_type.py) and preset_file_format.md Section 7.9 lists it; the presets session asked that the IMPEDANCE list
  of scripts_archive/presets/check_preset_format_examples.py name it too;
- the spectrum's `invert` (Invert second, framework_plan.md Section 85.6): the spectrum section's builder, its known
  fields and its message keys in preset.cpp, its row in preset_file_format.md Section 7 and the checker's spectrum list.
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

EDITS = [
    ("notes/framework/scripts_archive/presets/check_preset_format_examples.py",
     "    \"spectrum\": [\"nfft\", \"window\", \"overlap\", \"average\", \"length_by\", \"count\", \"seconds\", \"cross\", \"pair\", \"triggered\",\n"
     "                 \"reject_overload\", \"vector\", \"units\", \"octave_bands\", \"band_power\"],\n",
     "    \"spectrum\": [\"nfft\", \"window\", \"overlap\", \"average\", \"length_by\", \"count\", \"seconds\", \"cross\", \"pair\", \"invert\",\n"
     "                 \"triggered\", \"reject_overload\", \"vector\", \"units\", \"octave_bands\", \"band_power\"],\n"),
    ("notes/framework/scripts_archive/presets/check_preset_format_examples.py",
     "    \"impedance\": [\"mode\", \"u1\", \"u2\", \"input_type\", \"outputs\", \"dbfs\", \"r\", \"low_hz\", \"high_hz\", \"points\", \"settle_ms\",\n",
     "    \"impedance\": [\"mode\", \"u1\", \"u2\", \"input_type\", \"input_ohm\", \"outputs\", \"dbfs\", \"r\", \"low_hz\", \"high_hz\", \"points\",\n"
     "                  \"settle_ms\",\n"),
    ("gateway/src/preset.cpp",
     "    keys(d, s, sp, {\"triggered\", \"reject_overload\", \"vector\"});\n",
     "    keys(d, s, sp, {\"invert\", \"triggered\", \"reject_overload\", \"vector\"});  // invert: plan Section 85.6\n"),
    ("gateway/src/preset.cpp",
     "        unknown(\"spectrum\", x, {\"nfft\", \"window\", \"overlap\", \"average\", \"length_by\", \"count\", \"seconds\", \"cross\", \"pair\",\n"
     "                                \"triggered\", \"reject_overload\", \"vector\", \"units\", \"octave_bands\", \"band_power\"});\n",
     "        unknown(\"spectrum\", x, {\"nfft\", \"window\", \"overlap\", \"average\", \"length_by\", \"count\", \"seconds\", \"cross\", \"pair\",\n"
     "                                \"invert\", \"triggered\", \"reject_overload\", \"vector\", \"units\", \"octave_bands\",\n"
     "                                \"band_power\"});\n"),
    ("gateway/src/preset.cpp",
     "        keys(o.d, o.o, x, {\"nfft\", \"window\", \"overlap\", \"average\", \"length_by\", \"count\", \"seconds\", \"cross\", \"triggered\",\n"
     "                           \"reject_overload\", \"vector\"});\n",
     "        keys(o.d, o.o, x, {\"nfft\", \"window\", \"overlap\", \"average\", \"length_by\", \"count\", \"seconds\", \"cross\", \"invert\",\n"
     "                           \"triggered\", \"reject_overload\", \"vector\"});\n"),
    ("notes/framework/preset_file_format.md",
     "| | `cross`, `pair` | `\"off\"`, `\"real\"` or `\"magnitude\"`; two different inputs from 1, `[1, 2]` |\n",
     "| | `cross`, `pair` | `\"off\"`, `\"real\"` or `\"magnitude\"`; two different inputs from 1, `[1, 2]` |\n"
     "| | `invert` | `true`: the pair's second input taken with the opposite sign, Invert second (`framework_plan.md`, "
     "Section 85.6) |\n"),
]


def main():
    if "\"input_ohm\"" in Path(EDITS[0][0]).read_text(encoding="utf-8"):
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
