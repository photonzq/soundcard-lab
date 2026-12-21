# The rows of this folder's scripts in scripts_archive/README.md for plan Section 123 as built: the numbers and figure
# scripts now cover ten signals, and the build's scripts are added after insert_section123.py. edit(text) returns the
# README's text with the rows; run as a script from the repository root it rewrites the README in place.
import pathlib

ROWS = [
    ("tip_multitone_levels.py", "The Generator page's Kind information bubble (`generator.html`): the multitone's level "
     "the peak of the tones' sum, each tone's share $a_i = a\\,r_i/\\sum_j r_j$ from Tone levels, and the Signal list's "
     "behaviour."),
    ("generator_js_multitone.py", "The Generator page's source dialog (`generator.js`): the multitone among the kinds whose "
     "level is a peak, its summary named by its signal and levelled by the sum's peak, Tone levels and the Signal list "
     "followed, sent and wired."),
    ("wrap_generator_js.py", "Three lines over 120 characters that the change above added to `generator.js`, wrapped."),
    ("tidy_generator_js.py", "The comment and two lists that the wrap broke, refilled; the signal's key sent only with a "
     "multitone."),
    ("app_js_multitone.py", "The main page's source dialog (`app.js`): Tone levels and the Signal list followed from the "
     "state, sent with each tone's level and the key, wired; the sources line names the signal and says \"dBFS peak of "
     "the sum\"."),
    ("units_text_multitone.py", "The Generator page's notes on units (the Units bubble in `generator.html`, "
     "`SOURCE_UNITS` in `generator.js`): the multitone's level the peak of its tones' sum, no longer each tone's."),
    ("checks_multitone.py", "The page checks: `generator_page_check.js`'s multitone summary (a deliberate change of its "
     "reference) and 12 new checks in `page_logic_check.js`; the usability check's label changed by hand."),
    ("linux_run_all.sh", "On the Linux computer: build the tree, run every engine diagnostic and gateway check and the "
     "Node page checks, with a status file. Needs `opt_triage/nuc_build.sh` and `nuc_checks.sh` beside it in "
     "`tools/`."),
    ("notes_interfaces_preset.py", "`interfaces.md` (code 40's text and level limit, the source message's `level_db`, "
     "`tones` and `signal`, the level words) and `preset_file_format.md` (Table 9) as built."),
    ("section123_built.md", "The text of plan Section 123.7 as inserted."),
    ("notes_section123_built.py", "Plan Section 123 as built: Table 307's two added signals, the ten signals in Figure "
     "377's text, Figure 378's caption, Table 309's chosen cases, and Subsection 123.7 from `section123_built.md`."),
]
PAIRS = [
    ("| `multitone_presets/preset_numbers.py` | Numbers of plan Section 123: each two- and three-tone signal's tones",
     "| `multitone_presets/preset_numbers.py` | Numbers of plan Section 123: each of the ten two- and three-tone "
     "signals' tones"),
    ("| `multitone_presets/fig_multitone_presets.py` | Figure 377, the eight signals' tones and levels, and Figure 378, "
     "the design's flow diagram",
     "| `multitone_presets/fig_multitone_presets.py` | Figure 377, the ten signals' tones and levels, and Figure 378, "
     "the built design's flow diagram"),
]
ANCHOR = ("| `multitone_presets/insert_section123.py` | Plan Section 123 at the plan's end, the git-ignore line of "
          "`research_records/multitone_presets/local/` and these rows, each staged from the committed text. Argument: "
          "the repository root. | Historical |\n")


def edit(s):
    for old, new in PAIRS:
        if s.count(old) != 1:
            raise SystemExit(f"expected one match: {old[:70]!r}")
        s = s.replace(old, new)
    if s.count(ANCHOR) != 1:
        raise SystemExit("the anchor row is not there once")
    rows = "".join(f"| `multitone_presets/{n}` | {d} | Historical |\n" for n, d in ROWS)
    rows += ("| `multitone_presets/readme_rows_multitone.py` | These rows, and the two above them now counting ten "
             "signals. | Historical |\n"
             "| `multitone_presets/commit_multitone.py` | The build's two commits, code and notes, through a private "
             "index: the plan and this README built from HEAD's text by this work's scripts, since they hold other "
             "sessions' lines; every committed blob checked against its text. | Historical |\n")
    return s.replace(ANCHOR, ANCHOR + rows)


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    p.write_text(edit(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    print("README written")
