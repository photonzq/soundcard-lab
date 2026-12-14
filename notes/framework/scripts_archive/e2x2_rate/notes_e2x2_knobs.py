"""framework_plan.md, Section 66: the E2x2's knobs told apart (the user's request): the large knob printed MONITOR
sets the line output's level, while the smaller one printed INPUT and PLAYBACK, the manual's monitor mix knob and
toppingctl's Monitor Mix, sets the balance of the direct monitoring and has register 11 01. Adds Table 146 of the
front panel's controls from the manual's page 2 [U14], names "the mix knob" wherever the section said "Monitor Mix
knob", adds the MONITOR knob to what is left to read, and corrects Figure 163's panel block and caption
(fig_e2x2_hid.py). Run from the repository's root; each passage must be found exactly once; CRLF line endings kept."""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
FIG = Path("notes/framework/scripts_archive/e2x2_rate/fig_e2x2_hid.py")


def edit(path, pairs):
    b = path.read_bytes()
    eol = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (str(path), old[:80])
        t = t.replace(old, new)
    path.write_bytes(t.replace("\n", eol).encode("utf-8"))


KNOBS = """
**Two knobs carry "monitor" in their names, and only the mix knob has a published register.** Table 146 lists the front panel's
controls as the manual describes them [U14]. The large knob printed MONITOR sets the level of the rear LINE OUT, the
signal to the speakers. The smaller knob printed INPUT and PLAYBACK at its two ends, which the manual calls the
monitor mix knob and [U1] calls Monitor Mix, sets the balance between the live inputs and the computer's playback in
the direct monitoring while MON is lit; by the manual it does not change what the E2x2 sends to the computer. Only
this mix knob has a published register, 11 01. No source gives a register for the MONITOR knob, and none says whether
it acts before or after the device's digital meters of the line outputs; the registers 31 01 and 31 02 [U1] set a
digital line output level from the host and are not tied to the knob. Whether the MONITOR knob is analog or reports
anything on the HID channel is for a read with the controls moved to show (Sections 66.4 and 66.5).
In this section "the mix knob" is always the INPUT and PLAYBACK knob, never MONITOR.

*Table 146. The E2x2's front-panel controls, as printed and as the manual describes them (page 2, items 1 to 12)
[U14], with their registers on the HID channel as published in [U1].*

| Control, as printed (manual's item) | What it does [U14] | On the HID channel [U1] |
|---|---|---|
| The two input gain knobs, without a label (4) | The gain of the microphone, instrument or line input of IN1 and IN2 | None published; 21 04 and 22 04 set a digital input gain from the host and are not tied to the knobs |
| MON, one per input (5) | Direct monitoring: that input straight to the headphone output, mono to both sides, without delay | 21 01, 22 01, reported on change |
| INST (2) and 48V (3), one each per input | Line or instrument input; phantom power on the XLR socket | 21 03, 22 03; 21 02, 22 02 |
| MONITOR, the large knob (8) | The level of the rear LINE OUT, to the speakers | None published |
| The mix knob, printed INPUT and PLAYBACK (9) | While MON is lit, the balance between the live inputs and the computer's playback; not the level sent to the computer | 11 01, 0 to 100, reported when it turns |
| The headphone volume knob, the headphone symbol (10) | The headphone level | None: analog |
| GAIN (12) | The headphone gain, low or high | 11 02, the phone output's level, +17 or 0 dBu |
"""

edit(PLAN, [
    ("program use the MON buttons, their lamps and the Monitor Mix knob as its own controls and indicators.",
     "program use the MON buttons, their lamps and the mix knob (Table 146) as its own controls and indicators."),
    ("48 V, the phone output's level switch), and when the Monitor Mix knob turns;",
     "48 V, the phone output's level switch), and when the mix knob turns;"),
    ("| 11 01 | 0 to 100, 50 in the middle | reported when the knob turns | Monitor Mix balance |",
     "| 11 01 | 0 to 100, 50 in the middle | reported when the knob turns | The mix knob, printed INPUT and PLAYBACK "
     "(\"Monitor Mix\" in [U1]): the balance of the direct monitoring; not the MONITOR knob |"),
    ("| 10 06 | 1 | written; answered | Device information: firmware (10 04) and hardware (10 03) versions, settings, Monitor Mix |",
     "| 10 06 | 1 | written; answered | Device information: firmware (10 04) and hardware (10 03) versions, settings, the mix "
     "knob's position |"),
    ("The headphone volume knob is analog and has no register; no report of the input gain is published [U1].\n",
     "The headphone volume knob is analog and has no register; no report of the input gain is published [U1].\n" + KNOBS),
    ("directly (register 31 05 set to playback 1/2), MON and the Monitor Mix knob stay out of every path the program",
     "directly (register 31 05 set to playback 1/2), MON and the mix knob stay out of every path the program"),
    ("*Figure 163. The E2x2's front panel and the program: button presses and knob turns arrive as frames on the HID\n"
     "interface through the operating system's own HID driver;",
     "*Figure 163. The E2x2's front panel and the program: MON presses and turns of the mix knob (printed INPUT and\n"
     "PLAYBACK, not the MONITOR knob) arrive as frames on the HID interface through the operating system's own HID driver;"),
    ("| Monitor Mix knob as a level or step control | The reader | 101 positions; the knob also sets the monitor mix's balance |",
     "| The mix knob (INPUT and PLAYBACK) as a level or step control | The reader | 101 positions; the knob also sets the "
     "monitor mix's balance |"),
    ("**What is left to check under Windows.** A read while MON is pressed and the Monitor Mix knob is turned, the first step\n"
     "of Section 66.4 for the controls,",
     "**What is left to check under Windows.** A read while MON is pressed and the mix knob and the MONITOR knob are\n"
     "turned, one after the other, the first step of Section 66.4 for the controls, which also shows whether the MONITOR\n"
     "knob reports anything or moves the line outputs' meters (Table 146),"),
    ("  https://web.archive.org/web/20251011162546/https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf/)\n",
     "  https://web.archive.org/web/20251011162546/https://www.xmos.com/download/XMOS-Part-Numbers-and-Part-Markings(1).pdf/)\n"
     "- [U14] Topping, E2x2 user manual (Chinese), page 2, \"3. 部件与名称\", \"前面板\" (the front panel): the drawing with the\n"
     "  printed labels and items 1 to 12, among them 4 (输入增益旋钮, the input gain knobs), 5 (MON: 直接监听, direct\n"
     "  monitoring to the headphone output), 8 (MONITOR: 该旋钮调节后面板LINE OUT输出到音箱的信号电平大小, the level of\n"
     "  the rear LINE OUT to the speakers), 9 (监听混音旋钮, the monitor mix knob: the balance between the live input and\n"
     "  the computer's playback while MON is lit; 使用该旋钮不影响E2x2传输到电脑的信号的电平大小, it does not change the\n"
     "  level sent to the computer), 10 (耳机音量旋钮, the headphone volume knob) and 12 (GAIN, the headphone gain). The\n"
     "  pages are images; read rendered. https://download.topping.pro/downloads/e2x2.pdf (linked from\n"
     "  https://topping.pro/download/onxeZd)\n"),
])
edit(FIG, [
    ("  framework_e2x2_hid: the front panel's MON buttons and Monitor Mix knob reach the host as frames on the HID",
     "  framework_e2x2_hid: the front panel's MON buttons and mix knob (INPUT and PLAYBACK) reach the host as frames on the HID"),
    ('d.block("panel", 0, 0, "Front panel", ["MON buttons", "and lamps,", "Monitor Mix knob"], role="hw")',
     'd.block("panel", 0, 0, "Front panel", ["MON buttons", "and lamps,", "the mix knob"], role="hw")'),
])
print("Section 66 and fig_e2x2_hid.py updated")
