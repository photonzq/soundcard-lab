r"""Plan Section 145.14: the record lengths, the overlap, the average's modes and counts and the page's defaults, the
settings the design left to the build (Sections 145.8 and 145.13), as cases with what each implies: the lags each record
length reaches by both estimators, how long a record lasts, what an accumulator holds at the longest records, and the
spectrum's own lists and defaults the page could take. None is chosen. Inserted after Section 145.13 (before Section
146 if that is there); no new numbers. Runs after notes_correlation_page_list_rules.py; the file keeps its line endings.

The numbers: circular reach 0.175 N frames (0.7 N/4, Section 91), linear reach N - 1 frames (Eq. 527), one record N/fs;
a cross accumulator of the linear form holds N + 1 complex doubles of 16 bytes (2N-point transforms of real records),
the circular form's N/2 + 1; eight inputs give 8 autocorrelations and 28 pairs, 36 entries. Computed in
correlation_build_numbers below and printed with --numbers.

Usage: python notes_correlation_page_build_cases.py <repository root> | --numbers"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def correlation_build_numbers():
    rows = []
    for n in (256, 1024, 8192, 524288, 1048576, 2097152):
        rows.append((n, n / 48000.0, 0.175 * n / 48000.0, (n - 1) / 48000.0, (n + 1) * 16 / 1e6))
    return rows


if sys.argv[1:] == ["--numbers"]:
    for n, rec, circ, lin, acc in correlation_build_numbers():
        print(f"N {n}: record {rec * 1e3:.4g} ms, circular reach {circ * 1e3:.4g} ms, linear reach "
              f"{lin * 1e3:.4g} ms, linear cross accumulator {acc:.3g} MB (3 entries {3 * acc:.3g} MB, 36 entries "
              f"{36 * acc:.3g} MB)")
    raise SystemExit(0)


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


def bullets(items):
    return "\n".join(bullet(b) for b in items)


root = Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
plan = raw.replace("\r\n", "\n")
if "\n### 145.14 " in plan:
    raise SystemExit("Section 145.14 is there already")
if "\n### 145.13 " not in plan:
    raise SystemExit("Section 145.13 is missing")

S = ["### 145.14 The record, the overlap, the average and the defaults, as cases for the build",
     wrap_md(
         "The design left four settings to the build (Sections 145.8 and 145.13): the record lengths the page offers, "
         "the overlap, the average's modes and counts, and what a page opened for the first time shows. They are "
         "settings of the program, changed at any time; the cases below say what each implies, and the user chooses."),
     wrap_md(
         "**The record lengths.** A record of $N$ frames sets the lags: to $\\pm 0.175\\,N$ frames with the circular "
         "estimator (the search's $0.7\\,N/4$, Section 91) and to $\\pm (N - 1)$ with the linear one (Eq. 527); the "
         "first result comes after one record, $N/f_s$. At 48 kHz:"),
     bullets([
         "**The spectrum's list, 1024 to 524 288 points.** A record lasts 21.3 ms to 10.92 s; the circular estimator "
         "reaches 3.733 ms to 1.911 s, the linear one 21.31 ms to 10.92 s. The page can use the spectrum's FFT-length "
         "control and its list.",
         "**Shorter as well, from 256 points.** A record of 256 points lasts 5.33 ms and reaches 0.933 ms (circular) "
         "and 5.31 ms (linear): short delays, a path of up to 0.32 m or 1.82 m in air at 343 m/s, refreshed quickly, "
         "at little cost.",
         "**Longer as well, to 2 097 152 points.** Records of 1 048 576 and 2 097 152 points last 21.85 s and 43.69 s "
         "and reach 21.85 s and 43.69 s with the linear estimator; the first result waits a whole record. A linear "
         "cross accumulator holds $N + 1$ complex values of 16 bytes, 16.8 MB and 33.6 MB, so a pair's three entries "
         "take about 50 MB and 101 MB, and the 36 entries of eight inputs (8 autocorrelations and 28 pairs) 604 MB and "
         "1.21 GB; at 524 288 points the 36 entries take 302 MB.",
     ]),
     wrap_md(
         "At 192 kHz every time is a quarter as long: 524 288 points last 2.731 s, and 2 097 152 points 10.92 s."),
     wrap_md(
         "**The overlap.** Records overlap by the fraction $r$, and the page's curves refresh at each hop of "
         "$N(1 - r)$ frames."),
     bullets([
         "**The spectrum's list, none to 96.875 %.** Every overlap the spectrum offers, for both estimators.",
         "**None, 50 % and 75 %.** A shorter list.",
         "**Set by the estimator.** 50 % with the circular estimator, whose Hann window weights down the frames at the "
         "records' ends that the overlap takes up again, and none with the linear one, whose records carry no window, "
         "so that overlapping them takes the same frames again at full weight and adds less.",
     ]),
     wrap_md(
         "**The average.** Its modes are settled (Section 145.7): linear, exponential and the latest record only, with "
         "no peak hold, no vector average and no trigger. The cases are how they are offered:"),
     bullets([
         "**As the spectrum's averaging box** (`avg-box` on the main page): Linear, until stopped; Linear, records; "
         "Linear, duration; Exponential, records; Exponential, seconds; None (the latest record); a count of records "
         "or seconds typed; Restart averaging and Stop averaging; and Skip clipped records, which leaves out a record "
         "in which any sample reaches 0.999 of full scale.",
         "**Three modes:** Linear, records; Exponential, records; the latest record; a count typed, and Restart "
         "averaging.",
     ]),
     wrap_md(
         "**The defaults,** what a page shows while neither the gateway nor its browser holds its settings: a record "
         "length, an estimator, an overlap, an average and its count, the entries ticked (none, the first pair's "
         "cross, or every entry of the active inputs), the form of a cross entry (plain or the phase transform) and "
         "the offset of an output's pair (the FRA's delay kept, the gateway's offset record, or none). One case takes "
         "them from what the main page used: 8192 points, the circular estimator, 50 % overlap and the latest record "
         "only, as the spectrum's defaults, with the cross of inputs 1 and 2 ticked in the plain form, as the "
         "Cross-spectrum box's correlation showed, and no offset."),
     ]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.14 written")
