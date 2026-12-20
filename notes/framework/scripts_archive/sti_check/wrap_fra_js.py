"""One-off: wrap the STI section's long lines in fra.js. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend/web/fra.js"
s = p.read_text(encoding="utf-8")
pairs = [
    ('const STI_ROWS = [["speech", "typed_db", "Speech typed (dB SPL)", true], ["speech", "measured_dbfs", "Speech measured (dBFS)"],\n'
     '                  ["noise", "typed_db", "Noise typed (dB SPL)", true], ["noise", "measured_dbfs", "Noise measured (dBFS)"],\n'
     '                  ["noise", "file_dbfs", "Noise of the recording (dBFS)"]];',
     'const STI_ROWS = [["speech", "typed_db", "Speech typed (dB SPL)", true],\n'
     '                  ["speech", "measured_dbfs", "Speech measured (dBFS)"],\n'
     '                  ["noise", "typed_db", "Noise typed (dB SPL)", true],\n'
     '                  ["noise", "measured_dbfs", "Noise measured (dBFS)"],\n'
     '                  ["noise", "file_dbfs", "Noise of the recording (dBFS)"]];'),
    ('    const setField = (id, v) => { const f = el(id); if (f && f !== focused && v !== undefined && v !== null && String(v) !== f.value) f.value = String(v); };',
     '    const setField = (id, v) => {\n'
     '        const f = el(id);\n'
     '        if (f && f !== focused && v !== undefined && v !== null && String(v) !== f.value) f.value = String(v);\n'
     '    };'),
    ('    put(prog, "className", "small msg-line" + (!busy && st.message && !/measured\\.$/.test(st.message) ? " status-warning" : ""));',
     '    const warn = !busy && st.message && !/measured\\.$/.test(st.message);\n'
     '    put(prog, "className", "small msg-line" + (warn ? " status-warning" : ""));'),
    ('    dlg.style.top = Math.round(Math.max(8, Math.min(panel.top - r.height - 8, window.innerHeight - r.height - 8))) + "px";',
     '    const top = Math.min(panel.top - r.height - 8, window.innerHeight - r.height - 8);\n'
     '    dlg.style.top = Math.round(Math.max(8, top)) + "px";'),
    ('el("sti-file-ch").addEventListener("change", e => stiSend({action: "settings", noise: {file_channel: e.target.value.trim()}}));',
     'el("sti-file-ch").addEventListener("change",\n'
     '    e => stiSend({action: "settings", noise: {file_channel: e.target.value.trim()}}));'),
    ('    const cols = ["band", "centre_hz", "low_hz", "high_hz", "mti", "mti_response", "speech_db", "noise_db", "c_noise",\n'
     '                  "c_aud", "inr_db", ...mods.map(f => "m_" + f + "_hz"), ...mods.map(f => "m_eff_" + f + "_hz"), "note"];',
     '    const cols = ["band", "centre_hz", "low_hz", "high_hz", "mti", "mti_response", "speech_db", "noise_db", "c_noise",\n'
     '                  "c_aud", "inr_db", ...mods.map(f => "m_" + f + "_hz"), ...mods.map(f => "m_eff_" + f + "_hz"),\n'
     '                  "note"];'),
    ('    const url = URL.createObjectURL(new Blob([[...head, cols.join(","), ...lines, ""].join("\\r\\n")], {type: "text/csv"}));',
     '    const text = [...head, cols.join(","), ...lines, ""].join("\\r\\n");\n'
     '    const url = URL.createObjectURL(new Blob([text], {type: "text/csv"}));'),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
print("ok")
