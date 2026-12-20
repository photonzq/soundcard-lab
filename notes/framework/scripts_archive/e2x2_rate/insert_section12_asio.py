"""Inserts Section 12 of the frame-drops note (the slip test through ASIO under Windows) from section12_asio.md beside
this script into e2x2_frame_drops.md before its references, and adds three pointers to it: a sentence after the
introduction's paragraph, a bullet after the summary's last one, and a sentence after Section 10.7's last paragraph,
which said the openings through ASIO had to wait for the engine. Two edits of the draft come first: the capture FIFO
named as Section 8.16 names it, and the upper tail of Eq. (17)'s binomial named. Refuses unless the note's highest
section, equation, table and figure are 11, 32, 26 and 15, Section 12 is absent and every anchor occurs once; then
nothing is written. Keeps the note's line endings.

    python insert_section12_asio.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTE = HERE.parents[1] / "e2x2_frame_drops.md"
DRAFT = HERE / "section12_asio.md"

DRAFT_EDITS = [
    ("captured frames belonged, $24 - 48 = -24$ frames: XMOS's capture FIFO sends packets of zeros while it refills after\n"
     "an underflow and drops its oldest packets when it overflows, which, in turn, would leave this mark (an inference).",
     "captured frames belonged, $24 - 48 = -24$ frames: the capture FIFO of XMOS's reference firmware (lib_xua) sends\n"
     "packets of zeros while it refills after an underflow and drops its oldest packets when it overflows, which, in turn,\n"
     "would leave this mark (an inference)."),
    ("the chance $6.1 \\times 10^{-4}$ (Eq. 17); against the openings through WASAPI the chance is 0.14.",
     "the chance $6.1 \\times 10^{-4}$ (the upper tail of Eq. (17)'s binomial); against the openings through WASAPI the\n"
     "chance is 0.14."),
]

INTRO_OLD = ("better described as a change of state after the first later slip; the earlier sections have\n"
             "been revised to agree with it.\n")
INTRO_NEW = ("better described as a change of state after the first later slip; the earlier sections have\n"
             "been revised to agree with it. Section 12 records the slip test through ASIO under Windows.\n")

SUMMARY_OLD = ("  had the size of the Linux slips and the drops most likely come from the host's side (Sections 10.3 and 10.4).\n"
               "\n")
SUMMARY_NEW = ("  had the size of the Linux slips and the drops most likely come from the host's side (Sections 10.3 and 10.4).\n"
               "- **Through ASIO the drops remain, of two kinds.** In ten openings of 500 s through ASIO under Windows, three\n"
               "  openings had a playback slip, a silence of 26 to 41 packets, and three capture-path events came, a packet of\n"
               "  zeros in the capture that shortens the loop by one packet, which Linux showed once in all its runs; none came\n"
               "  in the first minute, and the ASIO position never jumped (Section 12).\n"
               "\n")

S107_OLD = ("ASIO later\"), so the openings through ASIO wait for that work, while the openings in WASAPI's exclusive mode can run\n"
            "now.\n")
S107_NEW = ("ASIO later\"), so the openings through ASIO wait for that work, while the openings in WASAPI's exclusive mode can run\n"
            "now. Since then the engine runs on ASIO (`framework_plan.md`, Section 110.18), and Section 12 records the slip\n"
            "test through it.\n")


def highest(text):
    sec = max(int(m) for m in re.findall(r"(?m)^## (\d+)\. ", text))
    eq = max(int(m) for m in re.findall(r"\\tag\{(\d+)\}", text))
    tab = max(int(m) for m in re.findall(r"(?m)^\*Table (\d+)\.", text))
    fig = max(int(m) for m in re.findall(r"(?m)^!\[Figure (\d+)\]", text))
    return sec, eq, tab, fig


def main():
    draft = DRAFT.read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in DRAFT_EDITS:
        if draft.count(old) != 1:
            sys.exit(f"a draft anchor occurs {draft.count(old)} times: nothing written\n{old[:80]}")
        draft = draft.replace(old, new)
    raw = NOTE.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    got = highest(text)
    if got != (11, 32, 26, 15):
        sys.exit(f"the note's highest numbers are {got}, not (11, 32, 26, 15): nothing written")
    if "\n## 12. " in text:
        sys.exit("Section 12 exists already: nothing written")
    for old in (INTRO_OLD, SUMMARY_OLD, S107_OLD, "\n## References\n"):
        if text.count(old) != 1:
            sys.exit(f"an anchor occurs {text.count(old)} times: nothing written\n{old[:80]}")
    text = text.replace(INTRO_OLD, INTRO_NEW).replace(SUMMARY_OLD, SUMMARY_NEW).replace(S107_OLD, S107_NEW)
    at = text.index("\n## References\n")
    text = text[:at].rstrip("\n") + "\n\n" + draft.rstrip("\n") + "\n" + text[at:]
    DRAFT.write_bytes(draft.encode("utf-8"))  # the draft as inserted
    NOTE.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Section 12 inserted before the references, with its pointers; highest numbers:", highest(text))


if __name__ == "__main__":
    main()
