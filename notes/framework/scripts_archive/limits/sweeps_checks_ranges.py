"""The Sweeps checks after the caps were removed (plan Section 57). Reference data (sweep_calc.json): levels from
-150 dBFS are now a list; a level above 0 dBFS gives the new message; the "too many" cases now pass the memory guard
of 10^7 (140 dB in steps of 10^-5 dB, 14000001 levels; 20 Hz to 20 kHz at 5 x 10^6 a decade, 15000001 frequencies).
Page check (sweeps_page_check.js): 100 dB in steps of 5 x 10^-6 dB and of 9 x 10^-6 dB exceed 10^7 steps. Run once
from the repository's root."""
import json
from pathlib import Path

p = Path("gateway/checks/data/sweep_calc.json")
raw = p.read_bytes().decode("utf-8")
d = json.loads(raw)
for case in d["level_list"]:
    if case["name"] == "too_low":
        case["name"] = "below_minus_140"
        case["ok"] = True
        case.pop("error", None)
        case["values"] = [-150.0 + 10.0 * k for k in range(16)]
    elif case["name"] == "too_high":
        case["error"] = "the levels must lie at or below 0 dBFS (full scale)"
    elif case["name"] == "too_many":
        case["args"] = [-140.0, 0.0, 1e-5]
        case["error"] = "at most 10000000 levels (a memory guard)"
for case in d["freq_list"]:
    if case["name"] == "too_many":
        case["args"] = [20.0, 20000.0, 5e6]
        case["error"] = "at most 10000000 frequencies (a memory guard)"
# the file's own format: one space of indent, CRLF line ends
crlf = "\r\n" in raw
text = json.dumps(d, indent=1, ensure_ascii=False) + ("\n" if raw.endswith("\n") else "")
p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print("updated", p)

q = Path("frontend/checks/sweeps_page_check.js")
raw = q.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
pairs = [
    ('''P.set("sw-lstep", "0.01");
P.click("sw-start");
yes(`over 2000 steps: said ("${P.byId("sw-message").textContent}"), nothing sent`, P.sent.length === nSent &&
    /at most 2000/.test(P.byId("sw-message").textContent));
P.set("sw-lstep", "0.04");
yes(`SWP-17: still over 2000 steps: the error follows the fields ("${P.byId("sw-message").textContent}")`,
    P.byId("sw-message").textContent === "2501 levels by 1 frequency make 2501 steps; at most 2000." &&
    /status-error/.test(P.byId("sw-message").className));
P.set("sw-lstep", "2");
yes("SWP-17: within 2000 steps again: the error goes", P.byId("sw-message").textContent === "");''',
     '''P.set("sw-lstep", "0.000005");
P.click("sw-start");
yes(`over 10^7 steps (the memory guard): said ("${P.byId("sw-message").textContent}"), nothing sent`,
    P.sent.length === nSent && /at most 10000000/.test(P.byId("sw-message").textContent));
P.set("sw-lstep", "0.000009");
yes(`SWP-17: still over 10^7 steps: the error follows the fields ("${P.byId("sw-message").textContent}")`,
    P.byId("sw-message").textContent === "11111112 levels by 1 frequency make 11111112 steps; at most 10000000." &&
    /status-error/.test(P.byId("sw-message").className));
P.set("sw-lstep", "2");
yes("SWP-17: within 10^7 steps again: the error goes", P.byId("sw-message").textContent === "");'''),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
q.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", q)
