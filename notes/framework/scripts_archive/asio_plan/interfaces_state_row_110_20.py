import sys
from pathlib import Path
p = Path(sys.argv[1])
t = p.read_text(encoding="utf-8")
edits = [
    ("`format`, `exclusive`, true if it accepts a format in exclusive mode, and `in_use`; Section 17.6)",
     "`format`, `exclusive`, true if it accepts a format in exclusive mode, `in_use`, `rates`, the exclusive-mode "
     "rates in Hz, and since version 2 of the list `backend` (`system` or `asio`), `sizes`, an ASIO driver's buffer "
     "sizes in frames as the pages offer them, and `preferred_size`; Section 17.6)"),
    ("`share_mode`, `wait_mode`, `rate`, `channels`, `format`, `buffer_frames`, `measured_rate_hz`,",
     "`share_mode`, `wait_mode`, `rate`, `channels`, `format`, `buffer_frames`, `buffer_asked_ms` (the buffer asked, "
     "0 for the mode's default and on an ASIO driver), `asio` (true for a stream on an ASIO driver; Section 17.6), "
     "`measured_rate_hz`,"),
]
for old, new in edits:
    n = t.count(old)
    if n != 1:
        sys.exit(f"{n} occurrences of: {old[:60]}...; nothing written")
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="")
print("2 edits made")
