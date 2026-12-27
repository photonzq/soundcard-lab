"""One-off edit of notes/framework/framework_plan.md: Section 164.4, the user's direction for Section 164.3's listening
copy (a normalized file kept with the recording, made by a button on the Files page), the user's choices, the design
that follows from the recorder's files and the Files page, and what was built, with its checks. No numbered equation,
table, figure or reference is added (a late subsection takes none); it cites Eq. 564 and [M25].

    python edit_plan_164_4.py PLAN HASH

PLAN is the plan's path (the working file, or a copy of HEAD's text for the commit); HASH the commit of the code. The
subsection goes at the end of Section 164, before the next "## " heading if there is one; written again in place if it
is there (from its heading to the next "## " or "### " heading or the end).
"""
import sys
import textwrap

HEAD = "### 164.4 A normalized WAV kept with the recording (the user's direction and choices, as built)"

BODY = """
The user asked for the listening copy of Section 164.3 to be a file added to the recording, made when wanted by a
button on the Files page ("i think it would be a good idea to add a normalized file to the recording, which might be
created optionally in the files UI upon a button click"). The copy is then not a download made on demand outside the
recording's files, as 164.3 proposed, but a file kept in the data folder with them. The program otherwise leaves the
processing of a finished recording to other programs; this copy is made at the user's request, for listening, and the
measurement files stay as the recorder wrote them.

**What 164.3 keeps.** One constant gain $g$ from the largest absolute sample $p$ and a target $T$ (Eq. 564), for a
peak at $T$; the samples, the sidecar, the block records and every other export untouched; a gap of missed frames
stays zeros; silence ($p = 0$) gets no file and a message; a sample that is not finite refuses the copy; a peak above
the target gives an attenuation, shown as a negative gain. The gain is found from the sample peak, not the true peak
between samples.

**The user's choices.** The peak is −1 dBFS. The user asked for Zoom's level where its documentation gives one, and
−1 dBFS otherwise: the H1essential's manual says only that Normalize raises the volume "to the maximum possible without
causing the loudest sound (peak) in the data to distort" [M25], with no number, and neither do the H4essential's and
H6essential's. The 1 dB left also gives room to the peaks between samples, which a sample peak at full scale would let
clip on playback. One gain serves all channels of a stream's file, so that their relative levels stay; a recording's
input and output files each get their own. The copy is 24-bit integer PCM, which every player and editor takes. A
button, Normalize, only makes the copy; a link then downloads it.

**The file belongs to its recording.** The gateway groups a recording's files by their names, `NAME_STREAM.EXT`
(`rec_file_parts` in `gateway/src/record_files.cpp`), and its listing, Zip and Delete follow that grouping
(`gateway/src/record_web.cpp`). A name such as `NAME_input_norm.wav` would not parse, so the file would be neither
listed, zipped nor deleted with its recording. The copy takes the suffix `.norm.wav`, which the parser takes before
`.wav`: `NAME_input.norm.wav` is listed with recording NAME as stream `input`, goes into its Zip and is deleted with
it. It never matches the ordinary export's `NAME_input.wav`, so the WAV link, its test of a current export (the export
newer than the sidecar) and the Record panel's export never take it, and an ordinary download or Zip can never give a
scaled file in place of the measurement's.

**The gain travels in the file.** The copy holds a `LIST` chunk of type `INFO` before its samples, with the program's
name (`ISFT`) and a comment (`ICMT`) such as "Normalized copy of NAME_input.f32: gain +39.00 dB, sample peak -40.00
dBFS to -1.00 dBFS", which players and editors show and which the listing reads back to show the gain beside the file.
The sidecar is not written, since its time decides whether the ordinary export is current.

**How it is made.** The gateway reads the `.f32` file twice in blocks of 16 MiB, as the export copies it: once for $p$
and for samples that are not finite, once to write each sample times $g$, rounded to the nearest of the $2^{23}$ steps
of full scale. Memory stays bounded for any length; an hour of stereo at 48 kHz is 1.38 GB of samples, read twice. The
format tag is `WAVE_FORMAT_PCM` for one or two channels and `WAVE_FORMAT_EXTENSIBLE` with the PCM subtype and no
speaker positions for more, as Microsoft asks for more than two channels; past the WAV limit the file is RF64, as the
export writes it. The file is written under a temporary name and renamed when it is complete, as the WAV and HDF5
exports are, and a second request for the same copy while one is being made is refused.

**On the Files page.** Each finished stream's line gains, after its WAV and HDF5, the button Normalize, which asks the
gateway for the copy (the `files` message's action `normalize` with the stream's sidecar). While the copy is made its
share done stands in the button's place, as an export's does; once it is there a link, Normalized WAV, downloads it,
the gain in its title. A copy older than its sidecar counts as none and is offered again. The Recordings heading gains
an information icon that says what the copy is and that measurements use the recording itself; a refusal goes to the
data folder's line.
"""

BUILT = """
**As built** in `{h}`, with interfaces.md Section 15.5 and the rows of the `files` message and of `GET /api/files`.
`gateway/checks/norm_wav_check.cpp` checks the copy: the stereo second of Section 164.1 gives +39.00 dB, peaks of −1
and −21 dBFS and every sample the source's times the one gain to the nearest step; a peak in the last of many blocks
is found, with the share done rising to 1; zeros stay zeros; a negative peak and a peak above full scale are taken;
silence and a sample that is not finite are refused with no file left; RF64 holds the same samples; an odd mono file is
padded; three channels are written as `WAVE_FORMAT_EXTENSIBLE`. It also checks the names, and the gateway's side: the
listing before and after, the reply, a second request refused, a recording that has not ended refused, the download,
the Zip, Delete, and the ordinary WAV export byte for byte the same with the copy there. `files_page_check.js` checks
the page's button, the message it sends, the progress and the link.
{results}
"""


def main():
    path, h = sys.argv[1], sys.argv[2][:8]
    results = sys.argv[3] if len(sys.argv) > 3 else ""
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    wrapped = textwrap.fill(results, 120, break_long_words=False, break_on_hyphens=False)
    section = HEAD + "\n" + BODY + BUILT.format(h=h, results=wrapped).rstrip() + "\n"
    at = t.find(HEAD)
    if at < 0:
        start = t.find("\n## 164. ")
        if start < 0:
            sys.exit(f"{path}: no Section 164")
        nxt = t.find("\n## ", start + 1)
        if nxt >= 0:
            t = t[:nxt].rstrip("\n") + "\n\n" + section + "\n" + t[nxt + 1:]
        else:
            t = t.rstrip("\n") + "\n\n" + section
    else:
        ends = [i for i in (t.find("\n## ", at + 1), t.find("\n### ", at + 1)) if i >= 0]
        nxt = min(ends) if ends else -1
        t = t[:at] + section + ("\n" + t[nxt + 1:] if nxt >= 0 else "")
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("written", path)


if __name__ == "__main__":
    main()
