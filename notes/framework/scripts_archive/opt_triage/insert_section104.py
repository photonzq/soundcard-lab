"""C1, C2, C4, C7 and C8 built: plan Section 104 (section104.md) appended at the plan's end; performance_review.md's
rows for those claims, their reads and the paragraph on what is left for a decision brought up to date; the archive
index's rows for the scripts of Section 104. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent


def rewrite(rel, change):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = change(raw.replace("\r\n", "\n"))
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


def replace_once(s, a, b, what):
    if s.count(a) != 1:
        sys.exit(f"{what}: not found once: {a[:70]!r}")
    return s.replace(a, b)


def plan(s):
    if "\n## 104. " in s:
        sys.exit("the plan already has a Section 104")
    if "\n## 103. " not in s:
        sys.exit("the plan has no Section 103 to follow")
    # Section 104's numbers (Eq. 425 and Tables 245 and 246, claimed with them, stay unused; Figure 305 went to Section
    # 100.12): none may be in the plan already
    mine = {r"\\tag\{(\d+)\}": set(range(418, 425)), r"Table (\d+)": {244},
            r"Figure (\d+)": set(range(293, 305)) | {306}}
    for pat, nums in mine.items():
        taken = nums & {int(m) for m in re.findall(pat, s)}
        if taken:
            sys.exit(f"the plan already has {pat} {sorted(taken)}: check the numbers before inserting")
    section = (here / "section104.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    return s.rstrip("\n") + "\n\n" + section + "\n"


def perf(s):
    s = replace_once(s, "| holds; the review's 36 % and 84 % are 50 % and 85.7 % by the code's rule | larger, read below |",
                     "| holds; the review's 36 % and 84 % are 50 % and 85.7 % by the code's rule | taken on the user's word "
                     "(3bbf1945, plan Section 104): 5 s of eight channels at 192 kHz, 1024 points and 96.875 % fed in "
                     "748.5 ms before and 18.7 ms after |", "C1 row")
    s = replace_once(s, "| holds exactly | larger, read below with C1 |",
                     "| holds exactly | taken with C1 (3bbf1945), 6000 segments transformed a second to 25 |", "C2 row")
    s = replace_once(s, "a circular buffer would avoid it | holds | not worth a redesign, read below |",
                     "a circular buffer would avoid it | holds | not worth a redesign; the clip test and the preview's "
                     "history found beside it taken on the user's word (f5910970, 8f085bf3, plan Section 104) |",
                     "C4 row")
    s = replace_once(s, "| holds, the J-test included | worth doing, 23 ms a readout under the lock; read below |",
                     "| holds, the J-test included | taken on the user's word (c13906a7, plan Section 104), 115 ms a "
                     "second to 4.2 ms at 524 288 points |", "C7 row")
    s = replace_once(s, "it depends only on the rate and the length | holds | part of C7 |",
                     "it depends only on the rate and the length | holds | taken with C7 (c13906a7): the gains are "
                     "computed once per spectrum |", "C8 row")
    s = replace_once(s, """cannot show anyway. My read: the first form, if such settings are in use; otherwise leave it.
""", """cannot show anyway. My read: the first form, if such settings are in use; otherwise leave it. **Built** on the
user's word (plan Section 104, commit 3bbf1945), in the first form with one addition: without overload rejection only
the last segment of each feed that can be published is transformed, since the publication is decided after the feed.
Feeding 5 s of eight channels at 192 kHz and 96.875 % took 748.5 ms before and 18.7 ms after at 1024 points, and 1054
ms and 59 ms at 8192 points, with the same published spectra; Hold now keeps the spectrum last published.
""", "C1 read")
    s = replace_once(s, """circular history for the Generator preview are the parts worth doing, both small, if the user wants them.
""", """circular history for the Generator preview are the parts worth doing, both small, if the user wants them. **Built**
on the user's word (plan Section 104). The clip test compares the newest clipped sample's index with the segment's
first frame (f5910970): 5 s of a linear average with rejection, 8192 points and eight channels at 192 kHz, took 1289 ms
before and 1116 ms after, with the same segments rejected. The preview's history has a slack of a quarter of its length
instead of a ring (8f085bf3), since its readers need the newest frames in one piece: 10 s of eight channels at 192 kHz
took 247 ms before and 16 ms after at the gateway's 30 passes a second. The segment buffer is left as it was.
""", "C4 read")
    s = replace_once(s, """only the JSON. It touches `main_page.cpp` only and is ready to be built if the user wants it.
""", """only the JSON. It touches `main_page.cpp` only and is ready to be built if the user wants it. **Built** on the user's
word (plan Section 104, commit c13906a7): the rows' measurements, with the J-test's and the crosstalk, are kept with
the gateway's count of spectra taken and the measurement settings, and the frequency hints are taken from them as
before. A readout of an unchanged spectrum with unchanged settings writes the kept measurements out; the measurements'
time at 524 288 points and 48 kHz falls from 115 ms to 4.2 ms a second (plan Eq. 424).
""", "C7 read")
    s = re.sub(r"Nine fixes are taken \(C3, C9, C10, C13, C14, C18, C21, C22, C23\), C18 on the user's word after its "
               r"read\. These reads\nwait for the user: the latest-frame skip of unpublishable transforms \(C1, C2\); "
               r"the readout's cache of its spectral\nmeasurements \(C7, C8\), which this computer's 23 ms a readout "
               r"makes worth doing; the FIR previews' time response \(C24\); a\nlimit on the analysis load and its "
               r"cases \(C25\); and the harmonic playback's cap at 192 kHz and its cases \(found with C14\)\. One\n"
               r"finding is a bug rather than a cost, found by reading and not yet tested: the Meters log's readout "
               r"without an open page\n\(found with C7\)\. The half-band's wording \(C26\) is corrected in plan Section "
               r"99\.4 \(da960084\); the zoom's repeated\n",
               lambda m: """Fourteen claims are taken: C3, C9, C10, C13, C14, C21, C22 and C23 as small fixes, and on the user's word after
their reads C18 (plan Section 103) and C1, C2, C4's clip test and Generator preview history, C7 and C8 (plan Section
104); C4's own claim, the move of each segment's overlap, stays as it was. These reads wait for the user: the FIR
previews' time response (C24); a limit on the analysis load and its cases (C25); and the harmonic playback's cap at
192 kHz and its cases (found with C14). One finding is a bug rather than a cost, found by reading and not yet tested:
the Meters log's readout without an open page (found with C7). The half-band's wording (C26) is corrected in plan
Section 99.4 (da960084); the zoom's repeated
""", s, count=1)
    if "Fourteen claims are taken" not in s:
        sys.exit("decisions paragraph: not found")
    return s


ROWS = """| `opt_triage/fix_c1c2_skip.py` | C1, C2: the latest-frame spectrum transforms only the segments it can publish (`spectrum.h`, `spectrum.cpp`: `skip_before`, `skip_ahead`, `skipped`; `live.cpp` sets them before each feed); `core_checks` gains `check_latest_frame_skip`. Argument: the repository root. | Historical |
| `opt_triage/fix_c4_clip_scan.py` | C4, found beside it: overload rejection from the newest clipped sample's index (`clip_end`) instead of reading each segment again; `core_checks` gains `check_clip_scan`. Applied after `fix_c1c2_skip.py`. Argument: the repository root. | Historical |
| `opt_triage/fix_c4_history_slack.py` | C4, found beside it: the Generator preview's scope history with a slack of a quarter of its length (`processing.h`, `processing.cpp`: `room`, `w`); `main_check` gains `check_history_slack`. Argument: the repository root. | Historical |
| `opt_triage/fix_c7_readout_cache.py` | C7, C8: the readout's spectral measurements kept with the count of spectra taken and their settings (`main_page.cpp`, `main_page.h`: `main_spectral_measurement_runs`); `main_check`'s readout check reads the readout again and changes the band. Applied after `fix_c4_history_slack.py`. Argument: the repository root. | Historical |
| `opt_triage/opt_bench_c104_engine.cpp`, `opt_triage/opt_bench_c104_gateway.cpp` | Plan Section 104's before-and-after benchmarks: the latest-frame feed at 1024 and 8192 points and overload rejection with and without clipped samples, eight channels at 192 kHz, with hashes of what is published; the scope history in adds of 1/30 s and 10 ms. Built by `c104_nuc_run.sh` against both trees; Linux computer only. | Current |
| `opt_triage/c104_nuc_run.sh` | Plan Section 104 on the Linux computer's SSD: both trees built, the after tree's engine diagnostics and gateway checks, then the benchmarks alternately before and after, with a status file; with `bench` as the second argument only the benchmarks. Arguments: the work folder, optionally `bench`. | Current |
| `opt_triage/fig_c104.py` | Figures 293 to 304 of plan Section 104: a flow diagram for each design weighed (the latest-frame spectrum, the clip test, the scope history, the readout); the PNGs to `figures/`, the PDFs to the git-ignored `research_records/opt_triage/local/`. | Current |
| `opt_triage/fig_c104_bench.py` | Figure 306 of plan Section 104 from the benchmarks' outputs, with the rounds printed for Table 244. Arguments: the outputs' folder, the PNG, the PDF. | Current |
| `opt_triage/section104.md` | The text of plan Section 104 as inserted. | Historical |
| `opt_triage/insert_section104.py` | Plan Section 104 at the plan's end, performance_review.md's rows, reads and decisions paragraph for C1, C2, C4, C7 and C8, and these rows. Argument: the repository root. | Historical |
"""


def readme(s):
    anchor = "| `opt_triage/fix_section103_kappa.py` |"
    i = s.find(anchor)
    if i < 0 or s.count(anchor) != 1:
        sys.exit("README: the row of fix_section103_kappa.py is not there once")
    if "opt_triage/fix_c1c2_skip.py" in s:
        sys.exit("README: the rows are already there")
    j = s.index("\n", i) + 1
    return s[:j] + ROWS + s[j:]


rewrite("notes/framework/framework_plan.md", plan)
rewrite("notes/framework/performance_review.md", perf)
rewrite("notes/framework/scripts_archive/README.md", readme)
