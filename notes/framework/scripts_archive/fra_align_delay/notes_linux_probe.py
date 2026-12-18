"""Plan Section 89.8 replaced by section89_8.md (beside this script): the Linux loop's path measured by the probe
(0.119 s, a pilot 32 dB under the input's noise), Align delay of 3 s found it and a stepped run then completed; the
widened search kept as described, its premise (a 0.87 s path, read from a noise peak's offset) corrected. Run from the
repository's root."""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
new = (HERE / "section89_8.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
a = s.index("### 89.8 The pilot's search widened to the buffering plus 2 s\n")
b = s.index("\n## 90. ", a)
if s.count("### 89.8 ") != 1:
    raise SystemExit("Section 89.8 not found once")
s = s[:a] + new + s[b:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Section 89.8 replaced")
