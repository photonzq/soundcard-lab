"""Brings the impulse WAV of gateway/checks/data/fra_calc.json (impulse.wav_b64) up to date after the fmt chunk became
18 bytes with cbSize = 0 (IEEE float is not PCM). The new bytes are made twice, and must agree before anything is
written: by inserting the two zero bytes of cbSize into the old WAV (fmt size 16 -> 18, RIFF size + 2), and by the
Python twin, frontend/scm_client/fra.py's ImpulseResponse.wav, from the reference's own samples, rate and first frame.
Only wav_b64 changes; the file is first checked to be reproduced byte for byte by the JSON writer.
Usage: python -I fra_wav_reference.py <repository root>
"""
import base64
import json
import struct
import sys
from pathlib import Path

import numpy as np

root = Path(sys.argv[1])
sys.path.insert(0, str(root / "frontend"))
from scm_client import fra  # noqa: E402

path = root / "gateway" / "checks" / "data" / "fra_calc.json"
raw = path.read_bytes()
data = json.loads(raw)
if json.dumps(data).encode("utf-8") != raw:
    sys.exit("the JSON writer does not reproduce the file byte for byte; nothing written")
imp = data["impulse"]
old = base64.b64decode(imp["wav_b64"])
assert old[0:4] == b"RIFF" and old[8:12] == b"WAVE" and old[12:16] == b"fmt ", "not the expected RIFF/WAVE start"
assert struct.unpack("<I", old[16:20])[0] == 16, "the old fmt chunk is not 16 bytes"
riff = struct.unpack("<I", old[4:8])[0]
patched = (b"RIFF" + struct.pack("<I", riff + 2) + b"WAVE" + b"fmt " + struct.pack("<I", 18) + old[20:36]
           + b"\x00\x00" + old[36:])

twin = fra.ImpulseResponse.__new__(fra.ImpulseResponse)
twin.samples = np.frombuffer(base64.b64decode(imp["samples_f32_b64"]), dtype="<f4")
twin.rate = int(imp["rate"])
twin.first = int(imp["first"])
made = twin.wav()
if made != patched:
    sys.exit("the patched WAV and fra.py's differ; nothing written")
imp["wav_b64"] = base64.b64encode(patched).decode("ascii")
path.write_bytes(json.dumps(data).encode("utf-8"))
print(f"wav_b64 replaced: {len(old)} -> {len(patched)} bytes; the patch and fra.py agree byte for byte")
