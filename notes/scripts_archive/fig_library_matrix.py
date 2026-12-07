"""Figure: audio libraries for a home-built program, against the interfaces they reach and two measurement points.

The marks follow research_records/stack_findings.md, Section 3 (one block per library, with the summary table) and
Section 2.3 (how each library handles the ASIO SDK). A half-filled circle means optional or partial: ASIO that has to
be switched on at build time with the SDK fetched separately (PortAudio), ASIO through a prebuilt DLL whose licence
basis is not stated (python-sounddevice), or a backend without a macOS counterpart (NAudio's ALSA package).

The column "WASAPI gaps reported" asks whether a WASAPI capture discontinuity (AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY)
reaches the program: PortAudio's WASAPI code never reads the flag, miniaudio recovers it internally, RtAudio maps it
to RTAUDIO_INPUT_OVERFLOW, JUCE counts it in getXRunCount, and NAudio hands each packet's flags to the program.

Writes figures/library_matrix.png (600 dpi) and .pdf.  Run:  python fig_library_matrix.py
"""

from pathlib import Path

from fig_program_matrix import draw_matrix

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "library_matrix"

GROUPS = [
    ("Windows interfaces", ["MME", "DirectSound", "WASAPI shared", "WASAPI exclusive", "WDM-KS", "ASIO"]),
    ("Other systems", ["macOS", "Linux"]),
    ("For measurement", ["WASAPI gaps reported", "Permissive licence"]),
]

ROWS = [
    ("PortAudio (C)", "Y Y Y Y Y P  Y Y  N Y"),
    ("python-sounddevice", "Y Y Y Y Y P  Y Y  N Y"),
    ("RtAudio (C++)", "N Y Y N N Y  Y Y  Y Y"),
    ("JUCE (C++)", "N Y Y Y N Y  Y Y  Y N"),
    ("miniaudio (C)", "Y Y Y Y N N  Y Y  N Y"),
    ("NAudio (C#)", "Y Y Y Y N Y  N P  Y Y"),
]

if __name__ == "__main__":
    draw_matrix(GROUPS, ROWS, OUT, figsize=(6.4, 3.4), partial_label="Optional or partial")
