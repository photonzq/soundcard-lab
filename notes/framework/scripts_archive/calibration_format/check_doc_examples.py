"""The two JSON blocks quoted in calibration_file_format.md equal the example files (the set's elided settings filled in
from the thru's)."""
import json
import re
import sys
from pathlib import Path

fw = Path(sys.argv[1])
doc = (fw / "calibration_file_format.md").read_text(encoding="utf-8")
blocks = re.findall(r"```json\n(.*?)\n```", doc, re.S)
print(f"{len(blocks)} JSON blocks")
ex = fw / "research_records" / "calibration_format"
s_file = json.loads((ex / "example_impedance_set.json").read_text(encoding="utf-8"))
c_file = json.loads((ex / "example_calibration.json").read_text(encoding="utf-8"))
s_doc = json.loads(blocks[0].replace("…", '"__SAME__"'))
for k in ("open", "short", "load"):
    assert s_doc["steps"][k]["settings"] == "__SAME__"
    s_doc["steps"][k]["settings"] = s_doc["steps"]["thru"]["settings"]
c_doc = json.loads(blocks[1])
print("set block equals the file:", s_doc == s_file)
print("calibration block equals the file:", c_doc == c_file)
print("set steps' settings all equal in the file:",
      all(s_file["steps"][k]["settings"] == s_file["steps"]["thru"]["settings"] for k in ("open", "short", "load")))
