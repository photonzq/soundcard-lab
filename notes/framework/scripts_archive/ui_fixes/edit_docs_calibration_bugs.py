"""interfaces.md Sections 8.3, 22.4, 22.5 and 22.6 after the calibration bugs CAL-16, CAL-17, CAL-18, CAL-8 (the sweep
case) and the volume warning per direction (MTR-6, MAIN-9, CAL-4) of ui_audit.md were fixed. Argument: the repository
root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("| `tone` | `output`, `freq_hz`, `dbfs`, `on` | Plays tone 0 on that output at the peak level (code 20) or stops it (code 21), for the DMM |\n",
    "| `tone` | `output`, `freq_hz`, `dbfs`, `on` | Plays tone 0 on that output at the peak level (code 20) or stops it (code 21), for the DMM; refused while the Sweeps page's sweep plays tone 0 (\"refused: the sweep on the Sweeps page is using the tone\"; Section 26.3) |\n")
rep("| `set_output` | `output`, `v_dmm`, `a_fs` | $K_\\mathrm{out} = \\sqrt{2}\\, V_\\mathrm{DMM}/a$ (plan, Eq. 77) |\n",
    "| `set_output` | `output`, `v_dmm`, `a_fs` (optional) | $K_\\mathrm{out} = \\sqrt{2}\\, V_\\mathrm{DMM}/a$ (plan, Eq. 77); without `a_fs`, $a$ is the peak at which tone 1 plays on that output as the engine applied it (`tone.applied_dbfs`; a tone held at the level limit plays below the level asked for), and the reply adds \", from the tone's peak of -6.02 dBFS\"; refused while the tone does not play on that output (\"the tone does not play on output n; play it there and read the DMM first\") or its applied level is unknown (\"the level the tone plays at on output n is not known; play it again\") |\n")
rep("| `set_input` | `input`, `v_dmm`, `x_rms_fs` | $K_\\mathrm{in} = V_\\mathrm{DMM}/x_\\mathrm{rms}$ |\n",
    "| `set_input` | `input`, `v_dmm`, `x_rms_fs` (optional) | $K_\\mathrm{in} = V_\\mathrm{DMM}/x_\\mathrm{rms}$; without `x_rms_fs`, the last `read` of that input; refused with \"read input n first\" (and \"; the last reading is of input m\") when there is none or it is of another input |\n")
rep("| `set_spl` | `input`, `l_cal_db`, `level_dbfs` | $L_\\mathrm{FS} = L_\\mathrm{cal} - L_\\mathrm{dBFS}$ (plan, Eq. 79) |\n",
    "| `set_spl` | `input`, `l_cal_db`, `level_dbfs` (optional) | $L_\\mathrm{FS} = L_\\mathrm{cal} - L_\\mathrm{dBFS}$ (plan, Eq. 79); without `level_dbfs`, the last `read` of that input, refused as for `set_input` |\n")
rep("`volume_ok` (false when a Windows volume setting differs from the file's), `volume_message`, `message` (the reply to the\n"
    "last request)",
    "`volume_ok` (false when a volume setting differs from the file's), `volume_message`, and each direction apart:\n"
    "`volume_input_ok`, `volume_input_message`, `volume_output_ok`, `volume_output_message` (`volume_ok` and `volume_message`\n"
    "cover both). A message begins \"Windows' volume differs from the calibration's: \" on Windows and \"The system volume\n"
    "differs from the calibration's: \" elsewhere, then \"input +3.00 dB (calibrated at +0.00 dB)\", \"output -10.00 dB\n"
    "(calibrated at -6.00 dB)\" or both joined by \"; \". Then `message` (the reply to the last request)")
rep("the equaliser); the compensation (on or off, the tolerance); and Windows' volume settings against the file's, with the\n"
    "warning.\n",
    "the equaliser); the compensation (on or off, the tolerance); and the volume settings against the file's, with the\n"
    "warning (the panel \"Volume settings\"). The output's Set K sends no level: the gateway takes the level the tone plays at.\n"
    "Tone on names an empty or out-of-range level instead of sending it (\"refused here: enter output n's tone level, -60 to 0\n"
    "dBFS peak\"), and Set K and Set send an input's reading only when the last reading is of that input.\n")
rep("offers only what the calibration in force allows, converts with `factor` (FS to V or Pa) and `offset` (dBFS to dBV, dBu or dB SPL), and shows the volume warning beside the choice;",
    "offers only what the calibration in force allows, converts with `factor` (FS to V or Pa) and `offset` (dBFS to dBV, dBu or dB SPL), and shows beside the choice the volume warning of the kinds the page attached (`CalUnits.attach(select, {kinds})`): a page that converts only inputs (main page, Meters, Lock-in) warns only of the input's volume, the Generator only of the output's, the FRA and Sweeps pages of either, with the text of both when both differ; from a gateway without the split fields, the combined warning;")
rep("the main page) follow the gateway's values whenever they are not being edited, so that a value the gateway clamped or\n"
    "another window changed shows, and a click never sends an old value back.\n",
    "the main page) follow the gateway's values whenever they are not being edited, so that a value the gateway clamped or\n"
    "another window changed shows, and a click never sends an old value back. On the Calibration page the file's name, note,\n"
    "instruments and calibration frequency, each curve's rule and boost limit, and the tolerance keep the user's value from\n"
    "the first edit until it is sent and a state message carries it (or the user puts the gateway's value back); a sent value\n"
    "that the state does not carry within three state messages gives way to the gateway's; New and Load drop the edits of the\n"
    "file's fields.\n")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
