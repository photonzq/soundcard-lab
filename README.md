# Sound-card measurement program

Notes and prototypes for a measurement program that uses a PC audio interface as the digitiser: spectrum analysis,
filtering, lock-in and frequency-response measurements, and pulse-height analysis for gamma and X-ray spectroscopy.

## Layout

| Folder | Content |
|---|---|
| `notes/` | The survey and design note `Soundcard_measurement_apps_survey.md`, with its figures, the scripts behind every figure and number (`scripts_archive/`, indexed in its README) and the research records. Downloaded sources (`notes/sources/`) are kept locally and are not part of the repository. |
| `notes/framework/` | The framework plan for the first version, `framework_plan.md`, with its figures, scripts (`scripts_archive/`, indexed in its README) and the records of the first build's tests. Its downloaded sources (`notes/framework/sources/`) are kept locally as well. |
| `engine/` | The native engine prototype in C++ (see `engine/README.md`). |
| `gateway/` | The gateway, a compiled program between the engine and the pages, and its recorder (see `gateway/PORTING.md`). |
| `frontend/` | The pages (`web/`), their checks and the live checks, and the Python check library (see `frontend/README.md`). |

## Building

Windows first. See `engine/README.md` for the engine's build commands and the tools they need, and `frontend/README.md` for building the gateway and starting both with `start.ps1`.
