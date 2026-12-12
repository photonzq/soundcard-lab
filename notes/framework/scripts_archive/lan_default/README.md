# The page on the network by default

Interfaces Section 8.9: the gateway listens on every network interface unless started with `--local-only`, prints at
start where the page is opened, and the checks run local-only. The scripts made these edits; each runs from the
repository's root. The check of the printed lines is `gateway/checks/net_addresses_check.cpp`.

| Script | What it edited |
|---|---|
| `lan_gateway_main.py` | `gateway/src/main.cpp` (the default address, `--local-only`, the lines printed at start) and `gateway/CMakeLists.txt` (iphlpapi on Windows) |
| `lan_launcher_scripts.py` | The launcher (`launcher/launcher.cpp`) and `start.sh`: the same default and option |
| `lan_start_ps1.py` | `start.ps1`: `-LocalOnly` |
| `lan_checks.py` | `frontend/checks/gateway_cmd.py` and the two package checks: the gateway and the launcher started with `--local-only` |
| `lan_docs.py` | interfaces.md (Section 8, new Section 8.9, the recording panel, Section 27.5), framework_plan.md (Sections 37.4 and 38), BUILDING.md and the READMEs |
| `linux_fresh_docs.py` | BUILDING.md's "A fresh Linux machine, step by step", the CMake minimum and PipeWire's tools in the engine README, and README.md's pointer |
