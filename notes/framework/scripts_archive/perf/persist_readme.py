"""frontend/README.md: persist_measure.py in the tools row and in the Profiling section.

    python readme_persist_measure.py frontend/README.md"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
b = p.read_bytes().decode("utf-8")
crlf = "\r\n" in b
s = b.replace("\r\n", "\n")
if "persist_measure.py" in s:
    print("already there")
    sys.exit(0)
old = "`perf_profile.py` and `perf_sampler.py`, the profiler of the pages, the gateway and the engine (below, Profiling);"
new = ("`perf_profile.py` and `perf_sampler.py`, the profiler of the pages, the gateway and the engine, and "
       "`persist_measure.py`, the scope's persistence measured end to end (below, Profiling);")
assert s.count(old) == 1
s = s.replace(old, new)
old2 = r"""frontend/tools/perf_sampler.py 15` on the gateway's computer prints the engine's and the gateway's CPU and memory over
15 s by itself.
"""
new2 = r"""frontend/tools/perf_sampler.py 15` on the gateway's computer prints the engine's and the gateway's CPU and memory over
15 s by itself.

`frontend/tools/persist_measure.py` measures the scope's persistence (interfaces.md, Section 24) on this computer: it
starts the engine (both streams in shared mode), the gateway and a headless Edge, plays a 1 kHz tone at -20 dBFS through
the default output, sets the generator trigger, and for each of four settings compares the traces the engine counts per
second of capture with what the trigger allows, and reads the skipped and dropped counts, the pictures published and
received and their size on the connection:

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\persist_measure.py --page-timing --hidden --json persist.json
```

`--page-timing` also times the page's drawing of the scope and of the picture, `--hidden` then measures what a page
that reports itself hidden still receives and the time to its first picture when it shows again, and
`--save-pictures DIR` keeps a few pictures of each setting for measuring how they compress. Set `SCM_GATEWAY_BIN` to
measure another gateway build.
"""
assert s.count(old2) == 1
s = s.replace(old2, new2)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("written")
