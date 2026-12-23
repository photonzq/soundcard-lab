r"""Plan Section 145.16 and three corrections in place: what reading the code for the build found. The main page's
spectrum ticks are kept under `scm-ui:/:plot-spec-hidden` (Sections 145.8, 145.10, 145.11 said plot-spectrum-hidden);
the lock-in's `li-input` is its mode and its channels are number fields (`li-a`, `li-b`, `li-pch`, `li-f-in`,
`li-d-in`); the Sweeps' `sw-input` is raw or filtered and its channel lists are `sw-response` and `sw-reference`
(Sections 145.11 and 145.12 named the two wrongly). Section 145.16 states those corrections, the other findings (more
input lists, no shared list builder, the pages' list of links, no setting yet followed by every page, the output ring
read only by the FRA, the spectrum sent whole) and four cases: the correlation slot's room, the linear estimator's
peak search, the lock-in's number fields, and the output lists. Inserted after Section 145.15 (before Section 146 if
that is there); no new numbers. Runs after notes_correlation_page_build_choices.py; the file keeps its line endings.

The numbers (printed with --numbers): rows that fit a room R of 32-bit values, floor(R / (N/2 + 1)) circular and
floor(R / (2N - 1)) linear; a buffer of R values is 4R bytes and a slot holds two; the scope average's slot for
comparison, 10 s of every channel (live.h, live_max_trace_frames and live_slot_requests); the scatter of the linear
coefficient for two independent white noises, sigma = 1 / sqrt(K (N - |tau|)) at |tau| = f (N - 1), one record (K = 1).

Usage: python notes_correlation_page_code_findings.py <repository root> | --numbers"""
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

ROOMS = (1 << 22, 1 << 23, 1 << 24)


def rows_fit(room, n):
    return room // (n // 2 + 1), room // (2 * n - 1)


def sigma_edge(n, f, k=1):
    return 1.0 / math.sqrt(k * (n - f * (n - 1)))


if sys.argv[1:] == ["--numbers"]:
    for room in ROOMS:
        print(f"room 2^{room.bit_length() - 1}: {4 * room / 1e6:.4g} MB a buffer, {8 * room / 1e6:.4g} MB the slot; "
              f"rows at 524288 {rows_fit(room, 524288)}, at 131072 {rows_fit(room, 131072)}")
    print(f"scope average: 2 ch at 48 kHz {480000 * 2 * 4 / 1e6:.4g} MB a buffer; 8 ch at 192 kHz "
          f"{1920000 * 8 * 4 / 1e6:.4g} MB")
    for n in (1024, 8192):
        print(n, [f"{sigma_edge(n, f):.4f}" for f in (0.5, 0.7, 0.9)], f"last lag {sigma_edge(n, 1.0):.3f}")
    raise SystemExit(0)


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


def bullets(items):
    return "\n".join(bullet(b) for b in items)


def mb(x):
    return f"{x / 1e6:.3g}"


root = Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
plan = raw.replace("\r\n", "\n")
if "\n### 145.16 " in plan:
    raise SystemExit("Section 145.16 is there already")
if "\n### 145.15 " not in plan:
    raise SystemExit("Section 145.15 is missing")


def fix_paragraph(text, old, new, first=False):
    """Replace `old` (words separated by any white space) by `new` in the one paragraph of Section 145 holding it (with
    first, the first of several), and wrap that paragraph again (a bullet as a bullet)."""
    start = text.index("\n## 145. ")
    end = text.index("\n## 146. ") if "\n## 146. " in text else len(text)
    sec = text[start:end]
    paras = sec.split("\n\n")
    pat = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
    hits = [i for i, para in enumerate(paras) if pat.search(para)]
    if len(hits) != 1 and not (first and hits):
        raise SystemExit(f"{old!r} is in {len(hits)} paragraphs of Section 145")
    i = hits[0]
    para = paras[i]
    if para.startswith("- "):
        # a list: the bullet holding the phrase is wrapped again, the others stay
        items = re.split(r"\n(?=- )", para)
        out = []
        for item in items:
            if pat.search(item):
                joined = " ".join(line.strip() for line in item[2:].split("\n"))
                item = bullet(pat.sub(new, joined))
            out.append(item)
        paras[i] = "\n".join(out)
    else:
        paras[i] = wrap_md(pat.sub(new, " ".join(line.strip() for line in para.split("\n"))))
    return text[:start] + "\n\n".join(paras) + text[end:]


# the corrections in place
for _ in range(3):
    plan = fix_paragraph(plan, "`scm-ui:/:plot-spectrum-hidden`", "`scm-ui:/:plot-spec-hidden`", first=True)
plan = fix_paragraph(plan, "the lock-in's input (`li-input`), the FRA's response",
                     "the lock-in's channel fields (`li-a`, `li-b`), the FRA's response")
plan = fix_paragraph(plan, "the Sweeps' input (`sw-input`), the Impedance page's U1",
                     "the Sweeps' response and reference (`sw-response`, `sw-reference`), the Impedance page's U1")
plan = fix_paragraph(plan, "the lists of the lock-in (`li-input`, and the PLLs' inputs), the FRA",
                     "the lock-in's channel fields (`li-a` and `li-b` of a demodulator, `li-pch` of a PLL, "
                     "`li-f-in` of a fast demodulator and `li-d-in` of the delay probe), the lists of the FRA")
plan = fix_paragraph(plan, "the Sweeps (`sw-input`), the Impedance page", "the Sweeps (`sw-response`, `sw-reference`), "
                     "the Impedance page")

r22, r23, r24 = (rows_fit(r, 524288) for r in ROOMS)
s22, s23 = rows_fit(1 << 22, 131072), rows_fit(1 << 23, 131072)
sg1 = [sigma_edge(1024, f) for f in (0.5, 0.7, 0.9)]
sg8 = [sigma_edge(8192, f) for f in (0.5, 0.7, 0.9)]

S = ["### 145.16 What the code holds for the build: three corrections, and four cases",
     wrap_md(
         "Reading the code for the build (the engine's live analysis and results mapping, the gateway's zoom module "
         "and kept settings, and every page's channel lists) set three details of the sections above right, in "
         "place, and showed four choices the design had not reached."),
     wrap_md("**Corrected above.**"),
     bullets([
         "The main page keeps its spectrum's ticks under `scm-ui:/:plot-spec-hidden` (`channelTicks(\"spec\", ...)` "
         "in `app.js`; Section 68.5), not under `plot-spectrum-hidden`.",
         "The lock-in's `li-input` chooses one channel or the difference A - B; its channels are number fields from "
         "1 to 32: `li-a` and `li-b` of a demodulator, `li-pch` of a PLL, `li-f-in` of a fast demodulator and "
         "`li-d-in` of the delay probe (`lockin.html`).",
         "The Sweeps' `sw-input` chooses the raw or the filtered input; its channel lists are `sw-response` and "
         "`sw-reference`.",
     ]),
     wrap_md("**What else the code shows.**"),
     bullets([
         "**More input lists** than Section 145.11 named: the Generator's pass-through input (`d-input`), the "
         "modulation's inputs (`genmod.js`) and the meters' histogram channel (`mt-hist-ch`). Under the user's choice "
         "of every page that offers a channel (Section 145.12) they honour the list as well.",
         "**No shared list builder.** Every page builds its channel list itself, and nearly every one builds it again "
         "only when the channel count changes; each must build it again when the active list changes too.",
         "**The pages' list of links** names ten pages, in a copy on each of 13 pages; the zoom spectrum, XY and "
         "waterfall windows are not in it. The correlation page becomes its eleventh entry, since the list of pages "
         "reaches it (Section 145.8): the 13 copies and the checks that count ten links change.",
         "**No setting is yet followed by every page.** Each kept form (`spectrum_view`, `fra_settings`, "
         "`sweep_settings`, `meters_layout`) belongs to one page, though all follow the same rule (`follow.js`, "
         "Section 86.14). The active list is the first held for every page; `header.js`, which reads every state on "
         "every page, can hand it to each.",
         "**The output ring.** The engine's live analysis never reads it; only the FRA does (`read_window` in "
         "`fra_run.cpp`), and the averager reads it the same way for an output's pair. Command 97 already chooses "
         "between the offset $\\Delta$ (command 35) and the FRA's delay kept (bit 21 of its third integer), the "
         "precedent for the page's choice of offset (Section 145.12).",
         "**The rows go whole.** The main page sends every bin of its spectrum to the page as 32-bit floats, up to "
         "262 145 a row; the correlation's rows go the same way, so that the page finds a region's peak in the "
         "values it draws, by the gateway's rule (`meas_correlation_peak`), as Section 145.8 has it.",
     ]),
     wrap_md("**The cases,** settings of the program that the user sets:"),
     wrap_md(
         "**1. The room of the correlation's slot.** The results mapping is laid out when the engine starts, each "
         "slot with a fixed room of 32-bit values, held twice. A row of the circular estimator holds $N/2 + 1$ lags "
         "and one of the linear estimator $2N - 1$, so the room bounds the entries ticked at a time; a setting beyond "
         "it is refused with the most entries the record length and the estimator allow. For scale, the scope's "
         "triggered average holds 10 s of every channel: 3.84 MB a buffer for two channels at 48 kHz, 61.4 MB for "
         "eight at 192 kHz."),
     bullets([
         f"**$2^{{22}}$ values:** {mb(4 << 22)} MB a buffer, {mb(8 << 22)} MB the slot; at 524 288 points {r22[0]} "
         f"circular rows or {r22[1]} linear ones, at 131 072 points {s22[0]} or {s22[1]}.",
         f"**$2^{{23}}$ values:** {mb(4 << 23)} MB a buffer, {mb(8 << 23)} MB the slot; at 524 288 points {r23[0]} "
         f"or {r23[1]}, at 131 072 points {s23[0]} or {s23[1]}.",
         f"**$2^{{24}}$ values:** {mb(4 << 24)} MB a buffer, {mb(8 << 24)} MB the slot; at 524 288 points {r24[0]} "
         f"or {r24[1]}.",
     ]),
     wrap_md(
         "**2. Where the linear estimator's automatic peak is sought.** The circular estimator's is sought within "
         "$0.7\\,N/4$ (Section 91). The linear one's lags reach $\\pm (N - 1)$, but its sum at lag $\\tau$ holds "
         "$N - \\lvert\\tau\\rvert$ products. For two inputs of independent white noise each product has unit "
         "variance, so the coefficient there scatters by $\\sigma(\\tau) = 1/\\sqrt{K (N - \\lvert\\tau\\rvert)}$ over "
         "$K$ independent records: 1 at the last lag with one record, so that a value of largest magnitude sought to "
         "the ends would often be that scatter. With one record and $N = 1024$, at $\\lvert\\tau\\rvert = 0.5 (N - 1) "
         f"= 511.5$: $\\sigma = 1/\\sqrt{{1024 - 511.5}} = {sg1[0]:.4f}$. The cases, each with the page shading the "
         "lags beyond, as Figure 428 shades the circular estimator's:"),
     bullets([
         f"**Within $0.5 (N - 1)$:** $\\sigma$ at the edge {sg1[0]:.4f} at 1024 points and {sg8[0]:.4f} at 8192, one "
         "record.",
         f"**Within $0.7 (N - 1)$,** the circular estimator's fraction: {sg1[1]:.4f} and {sg8[1]:.4f}.",
         f"**Within $0.9 (N - 1)$:** {sg1[2]:.4f} and {sg8[2]:.4f}.",
     ]),
     wrap_md(
         "**3. The lock-in's channel fields.** They are numbers from 1 to 32 typed in, not lists, so they cannot "
         "offer the active channels alone:"),
     bullets([
         "**Lists of the active channels** in place of the five fields, a channel in use that the list leaves out "
         "shown as \"Ch 3 (not active)\" (Section 145.13): the lock-in then chooses its channels as every other page "
         "does, and the fixed limit of 32 goes.",
         "**The number fields kept,** their limit the input's channel count, a number naming an inactive channel taken "
         "and marked \"not active\" beside the field.",
     ]),
     wrap_md(
         "**4. The output lists.** The active outputs are ticked for the correlation page's output pairs (Section "
         "145.12). Other pages choose outputs too: the Generator's tones and sources, the FRA's, the Sweeps' and the "
         "Impedance page's output boxes, the lock-in's delay probe (`li-d-out`) and the offset measurement."),
     bullets([
         "**The correlation page only:** the other output lists keep every output, and the active outputs choose only "
         "the correlation page's output pairs.",
         "**Every output list:** they offer the active outputs only, an output in use kept and marked as an input is; "
         "a tone is then sent to an output not yet ticked only after ticking it.",
     ]),
     ]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.16 written, three corrections made above it")
