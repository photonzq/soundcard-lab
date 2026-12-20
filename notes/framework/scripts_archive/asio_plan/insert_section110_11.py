"""Appends plan Section 110.11 (a short loop without ASIO: what WASAPI, ALSA, JACK and PipeWire, the portable libraries
and wrapping ASIO drivers give; decision D9) from section110_11.md beside this script to framework_plan.md, and its
references: [W22] after [W21], [L6] to [L10] after [L5], [LX5] to [LX8] after [LX4].

Another session may have taken numbers in the meantime, so it refuses unless the plan's highest section, equation,
table and figure are 110, 448, 272 and 347, unless Section 110.11 and the new keys are absent, and unless each entry the
new references follow occurs exactly once; then nothing is written. Keeps the plan's line endings.

    python insert_section110_11.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110_11.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")

REFS = {
    "W21": """- [W22] Microsoft, Low Latency Audio (Windows drivers): section "Windows audio stack" (exclusive mode bypasses the
  audio engine; ASIO, which uses exclusive mode, is the other alternative for low latency) and the questions at its end
  (small buffers through AudioGraph or `IAudioClient3`).
  https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/low-latency-audio""",
    "L5": """- [L6] PortAudio, `src/hostapi/wasapi/pa_win_wasapi.c`, copy of 7 December 2026 from the repository, whose newest tag
  is v19.7.0: full duplex counted as one buffer (line 3266), the input polled in full duplex (lines 3904 and 3905),
  both events waited for when input and output are exclusive (lines 5934 to 5938 and 6030), the input started before
  the output (lines 5973 to 6015), one processor called with input and output (line 6505).
  https://github.com/PortAudio/portaudio
- [L7] JUCE, `modules/juce_audio_devices/native/juce_WASAPI_windows.cpp`, copy of 7 December 2026, whose change list's
  newest entry is version 9.0.6: the input's reservoir (lines 986 to 989), the output's wait for its event (lines 1179
  and 1185), and the thread's loop (lines 1558 to 1633: the input's event polled in exclusive mode at line 1601, the
  callback with input and output at line 1613, the output's copy at line 1630). https://github.com/juce-framework/JUCE
- [L8] D. Reid, miniaudio 0.11.26, `miniaudio.h`: on WASAPI, duplex processing tied to the playback device and a
  capture overrun treated as a desync (lines 24876 to 24884); on asynchronous back ends, a ring buffer between capture
  and playback (lines 44128 to 44137), five capture periods long and written two periods ahead (`ma_duplex_rb_init`,
  lines 59091 to 59110). https://github.com/mackron/miniaudio
- [L9] G. P. Scavone, RtAudio 6.0.1, `RtAudio.cpp`: WASAPI's capture and render clients initialised in shared mode
  (lines 5880 and 5991), ring buffers sized for input and output together (lines 5949 and 6055).
  https://github.com/thestk/rtaudio
- [L10] E. Dechamps, FlexASIO: README (universal ASIO drivers; ASIO4ALL and ASIO2KS on kernel streaming, ASIO2WASAPI on
  WASAPI's exclusive mode, FlexASIO on PortAudio) and FAQ ("Why am I getting glitches": scheduling is tighter with
  input and output than with either alone, even on one device). https://github.com/dechamps/FlexASIO""",
    "LX4": """- [LX5] ALSA project, the C library reference, PCM (digital audio) interface, the paragraph on linked streams
  (`snd_pcm_link` joins the state operations of two streams; `snd_pcm_hw_params_get_sync` gives a synchronization ID,
  equal for streams synchronized in hardware). https://www.alsa-project.org/alsa-doc/alsa-lib/pcm.html
- [LX6] JACK Audio Connection Kit, API reference: "Setting Client Callbacks" (`jack_set_process_callback`), "Port
  Functions" (`jack_port_get_buffer`: an input port's buffer holds the data from its connections, an output port's is
  written; port buffers are retrieved in each callback and not cached across process() callbacks) and `types.h`
  (`JackProcessCallback`, with the number of frames to process). https://jackaudio.org/api/group__ClientCallbacks.html ;
  https://jackaudio.org/api/group__PortFunctions.html ; https://jackaudio.org/api/types_8h.html
- [LX7] jackd(1), jackd2 1.9.21 (Debian bookworm), section "ALSA BACKEND OPTIONS": `-p` (frames between process()
  calls, default 1024; the capture latency is the period divided by the rate), `-n` (periods of playback latency, 2 by
  default and at least; 3 recommended for USB devices), `-D` (capture and playback ports, on by default).
  https://manpages.debian.org/bookworm/jackd2/jackd.1.en.html
- [LX8] PipeWire 1.6.12, pipewire.conf(5): `default.clock.quantum` 1024, `default.clock.min-quantum` 32,
  `default.clock.max-quantum` 8192. https://docs.pipewire.org/page_man_pipewire_conf_5.html""",
}
NEW_KEYS = ["W22", "L6", "L7", "L8", "L9", "L10", "LX5", "LX6", "LX7", "LX8"]


def highest(text):
    sec = max(int(m) for m in re.findall(r"(?m)^## (\d+)\. ", text))
    eq = max(int(m) for m in re.findall(r"\\tag\{(\d+)\}", text))
    tab = max(int(m) for m in re.findall(r"(?m)^\*Table (\d+)\.", text))
    fig = max(int(m) for m in re.findall(r"(?m)^!\[Figure (\d+)\]", text))
    return sec, eq, tab, fig


def main():
    raw = PLAN.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    got = highest(text)
    if got != (110, 448, 272, 347):
        sys.exit(f"the plan's highest numbers are {got}, not (110, 448, 272, 347): nothing written")
    if "### 110.11 " in text:
        sys.exit("Section 110.11 exists already: nothing written")
    for key in NEW_KEYS:
        if f"\n- [{key}] " in text:
            sys.exit(f"[{key}] exists already: nothing written")
    lines = text.split("\n")
    for key in REFS:
        hits = [i for i, ln in enumerate(lines) if ln.startswith(f"- [{key}] ")]
        if len(hits) != 1:
            sys.exit(f"[{key}] occurs {len(hits)} times: nothing written")
    for key, refs in REFS.items():
        i = next(k for k, ln in enumerate(lines) if ln.startswith(f"- [{key}] "))
        j = i + 1
        while j < len(lines) and lines[j].startswith("  "):  # the entry's continuation lines
            j += 1
        lines[j:j] = refs.split("\n")
    text = "\n".join(lines).rstrip("\n") + "\n\n" + SECTION + "\n"
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110.11 and [W22], [L6] to [L10], [LX5] to [LX8] written; new highest:", highest(text))


if __name__ == "__main__":
    main()
