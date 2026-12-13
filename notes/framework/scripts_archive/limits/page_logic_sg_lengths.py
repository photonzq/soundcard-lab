"""The page check of the FFT dialog after the spectrogram's lengths were extended (plan Section 57): 17 rows, 16 to
1048576, where there were 7, 256 to 16384. Run once from the repository's root."""
from pathlib import Path

p = Path("frontend/checks/page_logic_check.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
a = '''    check("the spectrogram's button retargets the open dialog: a row per length, 256 to 16384",
          (tbl.match(/<tr data-n=/g) || []).length, 7, 0);'''
b = '''    check("the spectrogram's button retargets the open dialog: a row per length, 16 to 1048576",
          (tbl.match(/<tr data-n=/g) || []).length, 17, 0);'''
assert s.count(a) == 1
s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
