"""framework_plan.md Section 41: Table 81 gains the three-hour run's results, Section 41.5 the run's findings with
Figures 110 to 112, and Section 42's figures move from 110-112 to 113-115 (reading order); the archive index follows.
Run from the repository's root."""
from pathlib import Path


def load(path):
    raw = Path(path).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), ("\r\n" if "\r\n" in raw else "\n")


def save(path, s, nl):
    Path(path).write_bytes(s.replace("\n", nl).encode("utf-8"))
    print("patched", path)


P = "notes/framework/framework_plan.md"
s, nl = load(P)

# ---- Section 42's figures: 110-112 become 113-115, highest first so that no number is changed twice ----
start42 = s.index("\n## 42. ")
head, tail = s[:start42], s[start42:]
for old, new in (("112", "115"), ("111", "114"), ("110", "113")):
    assert f"Figure {old}" not in head, old  # nothing before Section 42 cites these yet
    tail = tail.replace(f"Figure {old}", f"Figure {new}")
s = head + tail

# ---- Table 81 with its results ----
OLD_TABLE = s[s.index("*Table 81."):s.index("### 41.4 Choices made")]
NEW_TABLE = """*Table 81. The checks after the recording, their pass criteria and the three-hour run's results (Section 41.5).*

| What | Where it is read | Passes when | Result |
|---|---|---|---|
| The recording's end | Each sidecar's `ended`, `error` | `complete`, no error, for both streams | Both `complete`, no error |
| Frames | `frames`, `last_index - first_index` (`last_index` is the index after the last frame) | Both equal $N$ of Eq. (130) | 518 400 000 for each stream |
| Frames lost | `frames_missed`, `missed`, `block_records_lost` | 0, empty, 0 | 0, empty, 0 for each stream |
| The block records | `.blocks` | Contiguous: each record's `first_index` is the last one's plus its `frames`; their sum is $N$; no record carries `BLK_GAP`, `BLK_DISCONTINUITY`, `BLK_SILENT` or `BLK_SESSION_START` after the first | 5 153 510 records of the input and 5 123 467 of the output, contiguous, none flagged |
| The output's tone | Output 1, Eq. (134) | Every difference of consecutive blocks' phases within 0.01 rad of their median, every amplitude within $10^{-5}$ of $10^{-3}$ relative; the median difference reported as the frequency's error | Largest departure $8.1 \\times 10^{-12}$ rad (Figure 110), largest amplitude error $4.3 \\times 10^{-10}$; median difference $-4.9 \\times 10^{-15}$ rad, a frequency error of $-7.8 \\times 10^{-16}$ Hz |
| The silent output | Output 2 | Every sample exactly zero | No sample other than zero |
| The input | Input 1 and 2 | No run of 480 or more exact zeros (10 ms), which the recorder writes only for missed frames; the rms of each minute listed | Longest run of exact zeros 1 frame; the minutes' rms from $-30.9$ to $-27.2$ dBFS, median $-30.2$ dBFS |
| The clock | The input's block records: `qpc_100ns` against `first_index` | The card's rate against the machine's clock in parts per million, and the spread of the packets' arrival about that line (information, no criterion) | $-19.06$ ppm; spread 1.13 ms rms, 2.24 ms at most, from the time service's corrections (Figure 112) |
| Memory | The watcher's resident memory | No program's memory grows by more than 5 MB from the tenth minute to the end | 0.01 MB (engine), 0.00 MB (gateway), 0.01 MB (recorder) (Figure 111) |
| The queue to the disk | `queue_seconds` | Below 1 s throughout | 0.034 s at most |
| The exports | `recorder --export … --format auto` | A WAV of each stream, whose header gives the rate, the channels and $B$ bytes of data, and whose samples at 10 000 positions drawn at random equal the raw file's | Two WAVs of 4 147 200 000 bytes of data, 48 kHz, 2 channels; no sample differs |
| The listing | The gateway's `GET /api/files` | The recording listed with its files and their sizes | Listed, with its eight files |

"""
assert s.count(OLD_TABLE) == 1
s = s.replace(OLD_TABLE, NEW_TABLE)

RESULTS = """### 41.5 What the three-hour run showed

The run recorded from 02:43 to 05:43 on the machine's clock, with nothing else running on the machine, from the build
of `main` at 888c3bc. All 52 checks of Table 81 passed; the report, the watcher's log and the numbers behind the
figures are in `scripts_archive/marathon/data/`. Five findings follow.

**No frame was lost or repeated.** Both streams hold exactly the $N = 518\\,400\\,000$ frames of Eq. (130), their block
records join without a gap, and none is flagged. The output's tone shows it most directly (Figure 110): over 10 799
pairs of consecutive seconds, the largest departure of a phase difference from the median was $8.1 \\times 10^{-12}$
rad, $1.6 \\times 10^{10}$ times below the 0.13 rad that one frame lost or repeated would add (Eq. 133). What remains is
the rounding of the double-precision sums of Eq. (134), not the signal.

![Figure 110](figures/framework_marathon_phase.png)

*Figure 110. The output's tone over the three hours: for each pair of consecutive one-second blocks, the departure of
their phase difference from the median of all such differences (Eq. 134), on a logarithmic axis, against the step one
lost or repeated frame would cause (Eq. 133) and the pass threshold of Table 81. The 137 differences that were exactly
zero are drawn at $10^{-16}$ rad.*

**Nothing grew.** From the tenth minute to the end, the engine's resident memory changed by 0.01 MB (at 37.5 MB), the
gateway's by 0.00 MB (at 33.7 MB) and the recorder's by 0.01 MB (at 13.6 MB) (Figure 111), as Section 15.5 expects of
a recorder that writes what it copies. The queue to the disk held at most 0.034 s, about one 30 ms copy, so the disk
never fell behind. The programs used 5.4 % (engine), 0.60 % (gateway) and 0.64 % (recorder) of one processor core.

![Figure 111](figures/framework_marathon_memory.png)

*Figure 111. The resident memory of the engine, the gateway and the recorder, sampled every 30 s, less each one's
value at the tenth minute (dashed line). The rise while the programs start lies below the axis.*

**The exports at 96.6 % of the WAV's limit worked.** `--format auto` wrote a WAV for each stream, as Eq. (132) has it,
each with 4 147 200 000 bytes of data, and their samples equal the raw files'. The WAVs were removed after the check;
the raw recording (two sample files of 4.15 GB and two block files of 0.16 GB) stays in `~/soundcard-recordings` on the
test machine until the user deletes it.

**The card and the machine's timer run from one crystal, which the time service corrects for the timer only.** Against
the machine's clock the card ran $-19.06$ ppm slow, and the packets' arrival times scatter about the straight line by
1.13 ms rms (Figure 112). The scatter is no jitter of the card: it is made of curved segments whose kinks lie
2048 s apart, the polling interval of the machine's time service (systemd-timesyncd, `PollIntervalUSec=34min 8s`);
its last poll at 05:33:26 puts the earlier ones at 03:16, 03:51, 04:25 and 04:59, on the kinks at 0.55, 1.12, 1.70
and 2.27 h into the recording. At each poll the service steers the clock that the engine's packet times use
(`CLOCK_MONOTONIC`, `engine/src/alsa_stream.cpp`). The kernel's frequency correction, read after the run, is
$1\\,248\\,618$ in units of $2^{-16}$ ppm, that is

$$\\frac{1\\,248\\,618}{65\\,536} = 19.05\\ \\mathrm{ppm},$$

the size of the card's offset. The machine's timer is sped up by 19.05 ppm to keep time, and the card, left as it is,
then appears 19.06 ppm slow: both run from the same crystal, which is about 19 ppm slow. For a recording this means
that its sample index is the card's time, and converting it to the machine's clock takes the rate fitted over the span
in question, which here moved by a few parts per million between the service's polls.

![Figure 112](figures/framework_marathon_clock.png)

*Figure 112. The input's packets against the card's clock: each packet's arrival time on the machine's clock less the
straight line fitted through all 5 153 510 of them, whose slope gives $-19.06$ ppm; every 257th packet drawn. The
kinks lie 2048 s apart, at the polls of the machine's time service.*

**The input's level is the analog path's slow wander.** The headset's microphone gave $-30.2$ dBFS rms in the median
minute. In ten-second spectra at the 5th, 90th and 170th minute, 76 to 95 % of the power lies below 100 Hz, with the
largest lines between 0 and 3 Hz and at the 60 Hz mains, and the two channels carry the same microphone (correlation
0.992). The longest run of exact zeros was one frame. The level comes from the microphone and the codec, not from the
recorder.

**What this run does not cover.** Shared mode through PipeWire, Windows, an HDF5 export, a disk that stalls, and a page
kept open during the recording were not part of it.

"""
anchor = "\n## 42. "
assert s.count(anchor) == 1
s = s.replace(anchor, "\n" + RESULTS.rstrip("\n") + "\n" + anchor)
save(P, s, nl)

# ---- the archive index: the histogram shot's figure number, and the historical row noted ----
A = "notes/framework/scripts_archive/README.md"
s, nl = load(A)
o1 = "| Figure 112, `framework_histogram_page` (the shot after Fit)"
o2 = "live results (Eq. 137, now 142) and Figure 112;"
assert s.count(o1) == 1 and s.count(o2) == 1
s = s.replace(o1, "| Figure 115, `framework_histogram_page` (the shot after Fit)")
s = s.replace(o2, "live results (Eq. 137, now 142) and Figure 112 (now 115);")
save(A, s, nl)
