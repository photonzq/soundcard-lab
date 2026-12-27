"""One-off edit of notes/framework/interfaces.md for a stream's normalized copy (framework_plan.md, Section 164.4):
Section 15.5's files of a recording gain the copy, NAME_STREAM.norm.wav, which the gateway makes; the files message's
row gains the action normalize and its replies; the row of GET /api/files gains norm, norm_note, norm_making and
norm_done.

    python edit_interfaces_norm.py NOTE

NOTE is the note's path (the working file, or a copy of HEAD's text for the commit). Each old text must occur exactly
once.
"""
import sys

PAIRS = [
    ("""`events` as the dictionaries of the engine's events, and `error`). `recorder.exe --export SIDECAR [--format
auto|wav|rf64] [--out OUT]` writes a WAV or RF64 file of the samples beside them.
""", """`events` as the dictionaries of the engine's events, and `error`). `recorder.exe --export SIDECAR [--format
auto|wav|rf64] [--out OUT]` writes a WAV or RF64 file of the samples beside them.

A stream's normalized copy, `NAME_STREAM.norm.wav`, is the gateway's, never the recorder's: the Files page's Normalize
asks for it with the `files` message's action `normalize` and the stream's sidecar (framework_plan.md, Section 164.4,
the user's choices). It holds the samples times one gain that brings the largest absolute sample to −1 dBFS
(framework_plan.md, Eq. 564), as 24-bit integer PCM (`WAVE_FORMAT_PCM` for one or two channels,
`WAVE_FORMAT_EXTENSIBLE` for more; RF64 past the WAV limit), and a `LIST` chunk of type `INFO` before the samples whose
`ICMT` gives the gain, the peak and the target, such as "Normalized copy of NAME_input.f32: gain +39.00 dB, sample peak
-40.00 dBFS to -1.00 dBFS". It is one of the recording's files, listed, zipped and deleted with it; one older than the
sidecar counts as none. Silence and a sample that is not finite get no copy. The gateway makes it in a task of its
own, one at a time for a stream and not while its recording starts, runs or is deleted, under a temporary name renamed
when it is complete, and answers on the data folder's line: "Made NAME_input.norm.wav: gain +39.00 dB, sample peak
-40.00 dBFS to -1.00 dBFS." or "Not normalized: REASON".
"""),
    ("""`delete_recording` or `delete_snapshot` with `name`.""",
     """`delete_recording` or `delete_snapshot` with `name`, `normalize` with `sidecar` (a stream's normalized copy, Section 15.5)."""),
    ("""(`ok` or `error`: the data folder's replies, to `delete_recording` and `delete_snapshot`, on a line of their own beside the folder's tables, Section 8.2; absent until the first deletion)""",
     """(`ok` or `error`: the data folder's replies, to `delete_recording`, `delete_snapshot` and `normalize`, on a line of their own beside the folder's tables, Section 8.2; absent until the first of them)"""),
    ("""1 once the file is written, or null), `snapshots` (`name`, `time_utc`, `files`, `traces`), `hdf5` |""",
     """1 once the file is written, or null; `norm`, true when the stream's normalized copy `NAME_STREAM.norm.wav` exists and is newer than the sidecar, `norm_note`, its comment with the gain (null without a copy), `norm_making`, true while the gateway makes it, and `norm_done`, the share of it done then, or null; Section 15.5), `snapshots` (`name`, `time_utc`, `files`, `traces`), `hdf5` |"""),
]


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in PAIRS:
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


if __name__ == "__main__":
    main()
