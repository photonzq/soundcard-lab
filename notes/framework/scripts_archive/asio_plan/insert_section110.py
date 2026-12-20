"""Inserts plan Section 110 (ASIO in the engine; section110.md beside this script) at the end of framework_plan.md,
and its references: [L3] to [L5] after [L2], [U27] and [U28] before [NG1]. Another session may have taken numbers in
the meantime, so it refuses unless the plan's highest section is 109, its highest equation 445, table 266 and figure
343, and unless every anchor occurs exactly once; then nothing is written. Keeps the plan's line endings.

    python insert_section110.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / "framework_plan.md"
SECTION = (HERE / "section110.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")

L_ANCHOR = "- [L2] M. Reinecke, pocketfft for C++"
U_ANCHOR = "\n- [NG1] "
L_REFS = """- [L3] Steinberg, ASIO SDK 2.3 host interface, from a public copy of the SDK ("Copy of the Steinberg ASIO SDK"):
  `common/asio.h` (`ASIOGetBufferSize`: minimum, maximum, preferred size and granularity, $-1$ for powers of two and 0
  when the minimum equals the maximum; `ASIOCreateBuffers`: one of those sizes, two halves for each activated channel;
  `bufferSwitchTimeInfo` and `ASIOTime`, with the sample position and a system time derived on Windows from
  `timeGetTime()`; the `asioMessage` selectors `kAsioResetRequest`, `kAsioResyncRequest`, `kAsioLatenciesChanged`,
  `kAsioOverload` and `kAsioBufferSizeChange`, "not yet supported"; `ASIOGetLatencies`; `ASIOControlPanel`;
  `ASIOGetChannelInfo`; the sample types), `host/asiodrivers.cpp` (`loadDriver` removes the current driver first),
  `host/pc/asiolist.cpp` (`HKEY_LOCAL_MACHINE\\SOFTWARE\\ASIO`, the values `clsid` and `description`, `CoInitialize`,
  `CoCreateInstance`); the README ("Dual Licensing", "General Principle", "SDK Content" and the FAQ) and `LICENSE.txt`
  (2025, the Steinberg ASIO License or the GPL version 3). https://github.com/jcelerier/asio-2 ; the SDK itself:
  https://www.steinberg.net/asiosdk
- [L4] Steinberg Media Technologies, "New ASIO Open-Source License Paves Way for OBS Partnership", press release of
  15 October 2025: ASIO moved from a sole proprietary licence to a dual model with GPLv3.
  https://ocl-steinberg-live.steinberg.net/_storage/asset/808575/storage/master/Press%20Release%20-%202025-10-15%20-%20OBS%20Partnership-%20EN.pdf
- [L5] Steinberg, ASIO Usage Guidelines, for SDK version 2.3.4 of 16 October 2025 or higher: Section 1 (f: when ASIO is
  activated by hand, the "ASIO Compatible" logo in every dialog that enables or configures it), Section 2 (the logo in
  the context of the term "ASIO"), Section 4 (web pages), Section 14 (the official logos) and Section 15 (the ® sign
  at the first use; the sentence "ASIO is a registered trademark of Steinberg Media Technologies GmbH." in all product
  credits and documentation). In the SDK; a public copy:
  https://github.com/jcelerier/asio-2/blob/main/Steinberg%20ASIO%20Usage%20Guidelines.pdf"""
U_REFS = """- [U27] Thesycon, TUSBAudio Driver for Windows, User Manual, version 5.0.0 of 4 December 2020: Section 1.2, page 9
  (multi-channel devices; the ASIO buffer depth set in the driver's control panel); Section 3.1, page 24 (USB streaming
  buffers in whole frames of 1 ms, computed by the driver from the ASIO buffer setting and the sample rate); Section
  3.1.2, page 25 (Safe Mode). Thesycon does not publish it; a copy uploaded by a third party:
  https://www.scribd.com/document/1065826718/TUSBAudio-UserManual
- [U28] Thesycon, TUSBAudio revision history, V4.86.0 of 19 June 2020: the ASIO position jumps forward after a
  drop-out, "so position always reflects device stream position", and missed buffer-switch callbacks are skipped
  instead of being called in a loop to catch up. https://www.thesycon.de/usbaudio/TUSBAudio_history.txt"""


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
    if got != (109, 445, 266, 343):
        sys.exit(f"the plan's highest numbers are {got}, not (109, 445, 266, 343): nothing written")
    for anchor in (L_ANCHOR, U_ANCHOR):
        if text.count(anchor) != 1:
            sys.exit(f"{anchor.strip()[:40]!r} occurs {text.count(anchor)} times: nothing written")
    lines = text.split("\n")
    i = next(k for k, ln in enumerate(lines) if ln.startswith(L_ANCHOR))
    lines[i] = lines[i] + "\n" + L_REFS
    text = "\n".join(lines)
    text = text.replace(U_ANCHOR, "\n" + U_REFS + U_ANCHOR)
    text = text.rstrip("\n") + "\n\n" + SECTION + "\n"
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("plan Section 110 and [L3] to [L5], [U27], [U28] written; new highest:", highest(text))


if __name__ == "__main__":
    main()
