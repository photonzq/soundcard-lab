"""Inserts plan Section 69 (section69.md beside this script) before the References, pointers to it at the end of Sections
65.4 and 67.2 (in the plan and in the inserted copies section65.md and section67.md), and this change's rows in the
archive's README. Each anchor must occur exactly once; the files' line endings are kept. Argument: the repository root.

    python notes_link.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


P654 = ("the alignment held.", "the alignment held. Section 69 catches a slip in the act: whole packets of silence\n"
                               "inserted into the playback below the program.")
P672 = ("stream, repeated over several openings, would tell.",
        "stream, repeated over several openings, would tell; Section 69.3 has five such records.")

ROW_ANCHOR = ("| `../research_records/lockin_stability/lockin_stream-20261213-175153.csv` | The second lock-in record: the "
              "E2x2 at 192 kHz, 7735 s, as the Lock-in page saved it. | Plan Section 67 |\n")
ROWS = ROW_ANCHOR + """| `e2x2_rate/e2x2_chop_probe.py` | Starts the engine on the E2x2 in exclusive mode, plays 1 kHz at -10 dBFS on outputs 1 and 3, and records what the engine wrote to its output ring and what came back on inputs 1 to 3, with the streams' counters, the flagged block records, the engine's events and ALSA's status of both PCMs every 20 ms (plan Section 69.1). Arguments in its docstring. | `../research_records/e2x2_link/<run>/report.json` and `engine.txt`; the recorded rings themselves are not kept |
| `e2x2_rate/e2x2_chop_analyse.py` | Demodulates every whole cycle of each recorded channel: cycles below half amplitude, phase moves beyond 0.05 rad, lasting phase steps in frames, runs of exact zeros, the flagged blocks. Argument: a probe's output folder. | `../research_records/e2x2_link/<run>/analysis.txt` |
| `e2x2_rate/e2x2_rate_probe.py` | How fast each stream's write count and ALSA's hardware pointer of each PCM advance against the monotonic clock, with `--extra=--no-render` or `--extra=--no-capture` for one direction (plan Table 134). | `../research_records/e2x2_link/rate_192k_*.txt` |
| `e2x2_rate/slip_extract.py` | The window around a slip's run of zeros in a probe recording: the samples of inputs 1 and 3 and the phase of each cycle on inputs 1 to 3. Argument: a probe's output folder. | `../research_records/e2x2_link/slip_window_192k.npz` |
| `e2x2_rate/fig_slip.py` | Figure 169 of plan Section 69: the two-packet slip, the digital loop's samples and the phase of each cycle. Argument: the window file. | `framework_e2x2_slip` |
| `e2x2_rate/notes_link.py` | Inserts plan Section 69 from the file beside it, the pointers at the end of Sections 65.4 and 67.2, and these rows. | Historical |
| `e2x2_rate/section69.md` | The text of plan Section 69, as inserted. | Plan |
| `../research_records/e2x2_link/` | The probes' records: `run1`, `run_48000`, `run_96000` and `run_replug` with the bad connection (plan Section 69.2), `run_fixed` and `slip192_1` to `slip192_4` the five openings of Table 135, the rate counts of Table 134 and the slip's window. | Plan Section 69 |
"""


def main():
    plan = ROOT / "notes" / "framework" / "framework_plan.md"
    section = (HERE / "section69.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    edit(plan, [P654, P672, ("\n## References\n", "\n" + section + "\n## References\n")])
    edit(HERE / "section65.md", [P654])
    edit(HERE / "section67.md", [P672])
    edit(ROOT / "notes" / "framework" / "scripts_archive" / "README.md", [(ROW_ANCHOR, ROWS)])


if __name__ == "__main__":
    main()
