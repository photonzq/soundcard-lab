"""The modulation's as-built text moves from plan Section 100.12 to a new Section 105 at the plan's end, so that the
plan's equation, table and figure numbers run in reading order (Section 105's Eq. 425 and up would otherwise stand in
Section 100, before Sections 101 to 104 and their lower numbers). This script changes every citation of "Section 100.12"
in the build's code comments, checks, pages, interfaces.md and the archive's scripts to Section 105, and renames the
section's text file to section105.md (with git mv). The insertion script, notes_modulation_built.py, is changed by hand.

Each file must hold the citations listed for it; the script stops before writing anything if one does not. Line endings
are kept as each file has them.

Run:  python rename_to_section105.py <repository root>
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]

# Per file: (old, new) pairs, each to be found at least once; a pair names how often it must occur.
EDITS = {
    "engine/diagnostics/CMakeLists.txt": [("Section 100.12", "Section 105", 1)],
    "engine/diagnostics/mod_checks.cpp": [("Section 100.12", "Section 105", 1)],
    "engine/src/gen_mod.h": [("Section 100.12", "Section 105", 1)],
    "engine/src/gen_mod_coeffs.h": [("Sections 100.10 and 100.12", "Sections 100.10 and 105", 1)],
    "frontend/checks/generator_page_check.js": [("Section 100.12", "Section 105", 1)],
    "frontend/checks/generator_render_check.py": [("Sections 100.11 and 100.12", "Sections 100.11 and 105", 1)],
    "frontend/web/generator.css": [("Section 100.12", "Section 105", 1)],
    "frontend/web/genmod.js": [("Sections 100.11 and 100.12", "Sections 100.11 and 105", 1)],
    "gateway/checks/genmod_check.cpp": [("Section 100.12", "Section 105", 1)],
    "gateway/checks/preview_check.cpp": [("Section 100.12", "Section 105", 2)],
    "gateway/src/genmod.cpp": [("Sections 100.11 and 100.12", "Sections 100.11 and 105", 1)],
    "gateway/src/preview.cpp": [("Section 100.12", "Section 105", 1)],
    "gateway/src/processing.h": [("Section 100.12", "Section 105", 1)],
    "notes/framework/interfaces.md": [
        ("as decided in Sections 100.10 and 100.11 and built in 100.12:",
         "as decided in Sections 100.10 and 100.11 and built as Section 105 records:", 1),
        ("(the user's choice, framework_plan.md, Section\n  100.12)", "(the user's choice, framework_plan.md, Section\n  105)", 1),
        ("(framework_plan.md, Section 100.12)", "(framework_plan.md, Section 105)", 2),
    ],
    "notes/framework/scripts_archive/modulation/integrator_coefficients.py": [
        ("Sections 100.10 and\n100.12; Table 237", "Sections 100.10 and\n105; Table 237", 1),
        ("Sections 100.10 and 100.12, Table 237", "Sections 100.10 and 105, Table 237", 1),
    ],
    "notes/framework/scripts_archive/modulation/notes_modulation_interfaces.py": [
        ("as built (framework_plan.md, Section 100.12)", "as built (framework_plan.md, Section 105)", 1),
        ("as decided in Sections 100.10 and 100.11 and built in 100.12:",
         "as decided in Sections 100.10 and 100.11 and built as Section 105 records:", 1),
        ("(framework_plan.md, Section 100.12)", "(framework_plan.md, Section 105)", 2),
    ],
    "notes/framework/scripts_archive/modulation/update_gen_messages.py": [("Section 100.12", "Section 105", 1)],
    "notes/framework/scripts_archive/modulation/update_preview_reference.py": [("Section 100.12", "Section 105", 1)],
}


def main():
    out = {}
    for name, pairs in EDITS.items():
        path = ROOT / name
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new, count in pairs:
            n = text.count(old)
            if n != count:
                raise SystemExit(f"{name}: expected {count} of {old!r}, found {n}")
            text = text.replace(old, new)
        if "100.12" in text.replace("4100.12", ""):
            raise SystemExit(f"{name}: a citation of 100.12 is left")
        out[path] = text.replace("\n", "\r\n") if crlf else text
    for path, text in out.items():
        path.write_bytes(text.encode("utf-8"))
    src = ROOT / "notes" / "framework" / "scripts_archive" / "modulation" / "section100_12.md"
    if src.exists():
        subprocess.run(["git", "-C", str(ROOT), "mv", str(src.relative_to(ROOT)),
                        "notes/framework/scripts_archive/modulation/section105.md"], check=True)
    print(f"{len(out)} files changed; section100_12.md renamed to section105.md")


if __name__ == "__main__":
    main()
