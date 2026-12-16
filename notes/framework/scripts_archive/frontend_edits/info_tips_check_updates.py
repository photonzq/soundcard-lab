"""The page checks after the information tips were written again (info_tips_apply.py with the info_tips_texts_*.py
modules): each check that held a tip's old wording, or read a tip as plain text without equations, tests the same
requirement against the new text (the reference data follow the deliberate change). Each replacement must match exactly
once. Argument: the repository root.

    python info_tips_check_updates.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
CHECKS = ROOT / "frontend" / "checks"


def edit(name, pairs):
    p = CHECKS / name
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{name}: {len(pairs)} edits")


edit("lockin_units_check.js", [
    ("""/over the last 30 s, the strip chart's time span, or since Clear or Set demodulator/""",
     """/over the last 30 s, the strip chart's Time span \\(s\\)\\. They cover a shorter time when they started again since then: at Clear, at Set demodulator or Restart/"""),
    ("""/^The loop is the output queue \\(8\\.1 ms\\).*The crossover is the highest frequency/""",
     """/^The loop is the time from a change of the output to its arrival at the input, the sum of the output queue \\(8\\.1 ms\\).*The crossover is 1\\/\\(8 T\\), T being the loop: the highest frequency/"""),
])

edit("generator_page_check.js", [
    ("""    const bubble = (/<span id="pv-trig-help" class="info-pop" popover="manual">([^<]*)<\\/span>/.exec(html) || [])[1] || "";""",
     """    const bubble = ((/<span id="pv-trig-help" class="info-pop[^"]*" popover="manual">([\\s\\S]*?)<\\/span>/.exec(html) || [])[1] ||
        "").replace(/<[^>]+>/g, "");  // its text, any equations' markup left out"""),
    ("""/0 degrees is a sine's rising zero crossing and a waveform's start of cycle/.test(bubble)""",
     """/0 degrees is a sine's rising zero crossing, a square's rising edge/.test(bubble)"""),
    ("""/trigger level set/.test(bubble)""", """/at the Trigger level/.test(bubble)"""),
])

edit("input_controls_page_check.js", [
    ("""const bubble = /id="ic-kinds"[^>]*>([^<]*)</.exec(html);""",
     """const bubble = /id="ic-kinds"[^>]*>([\\s\\S]*?)<\\/span>/.exec(html);  // the kinds in the words of the Kind column"""),
    ("""yes(!!bubble && /Analog/.test(bubble[1]) && /Digital/.test(bubble[1]) && /0 dB/.test(bubble[1]) && /Unknown/.test(bubble[1]) &&
          /PipeWire/.test(bubble[1]))""",
     """yes(!!bubble && /analog/i.test(bubble[1]) && /digital/i.test(bubble[1]) && /0 dB/.test(bubble[1]) &&
          /unknown/i.test(bubble[1]) && /PipeWire/.test(bubble[1]) && !/<math/.test(bubble[1]))"""),
])

edit("meters_page_check.js", [
    ("""/dBV, dBu or dB SPL/.test(unitsPop.textContent)""",
     """/Volts \\(dBV, V\\), Volts \\(dBu, V\\) and Pascals \\(dB SPL, Pa\\)/.test(unitsPop.textContent)"""),
])

edit("page_logic_check.js", [
    ("""elements["engine-about"].textContent === "Accent colour from Windows settings" && !elements["engine-about-i"].hidden &&
      !/Accent colour/.test(elements.engine.textContent)""",
     """elements["engine-about"].textContent === "The pages' accent colour is the Windows accent colour of the gateway's " +
      "computer, read when the gateway started." && !elements["engine-about-i"].hidden &&
      !/accent colour/i.test(elements.engine.textContent)"""),
])

edit("record_page_check.js", [
    ("""/id="rec-about" class="info-pop"[^>]*>[^<]*size limit stops it/""",
     """/id="rec-about" class="info-pop"[^>]*>[^<]*Size limit set to Stop at a size stops it at Stop at \\(GB\\)/"""),
])

edit("fra_page_check.js", [
    ("""              "Gain is relative to the stimulus. Phase is relative to the measured alignment delay.");""",
     """              "Gain is the response over the stimulus as played, in the ratio Units sets (FS/FS under Full scale: " +
              "0 dB when the input reads the level played). Phase is relative to the stimulus, with the path's delay, " +
              "found from a 0.35 s noise burst before the steps, removed.");"""),
])

edit("filters_page_check.js", [
    ("""      presetText === "A preset fills in the settings; Apply loads them. Audio band, 20 Hz to 20 kHz: high-pass " +
      "Butterworth, order 4, at 20 Hz; low-pass Butterworth, order 8, at 20 kHz. The audio band." ? 1 : 0, 1, 0);""",
     """      presetText === "A preset fills in the High-pass and Low-pass panels, leaving the Imported coefficients and the " +
      "channels as they are; Apply loads them. Audio band, 20 Hz to 20 kHz: high-pass Butterworth, order 4, corner " +
      "(-3 dB) at 20 Hz; low-pass Butterworth, order 8, corner (-3 dB) at 20 kHz. The audio band." ? 1 : 0, 1, 0);"""),
    ("""new RegExp(`id="${bubble}" class="info-pop" popover="manual">[^]*?samples along the top`)""",
     """new RegExp(`id="${bubble}" class="info-pop[^"]*" popover="manual">[^]*?samples along the top`)"""),
])
