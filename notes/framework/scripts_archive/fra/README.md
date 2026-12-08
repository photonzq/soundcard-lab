# FRA development checks and records

Run the Python checks with the engine built using the `msvc-release` preset. They use that build by default. Set
`SCM_ENGINE_BIN` to use another build. Close any running measurement engine first. Both checks play audible signals
through the default audio output.

```powershell
& 'C:\ProgramData\anaconda3\python.exe' notes\framework\scripts_archive\fra\fra_end_to_end_check.py
& 'C:\ProgramData\anaconda3\python.exe' notes\framework\scripts_archive\fra\browser_check.py
```

- `fra_end_to_end_check.py` checks both stepped-sine modes, the exact 1 kHz anchor, scope and generator preview while
  a run is active, cancellation and result replay. It also checks a swept impulse, phase reference, float32 WAV and
  cancellation during a sweep. A stereo input enables its two-channel acoustic checks.
- `browser_check.py` drives the actual page in headless Edge with a stereo input, saves wide and narrow views and
  checks the CSV payload, impulse display and gate. Set `SCM_FRA_BROWSER_DIR` to choose the output folder.
- `stepped_pair_check.cpp` checks H1 and H2 against a synthetic signal with added output-side power. It gives
  `|H1| = 0.5`, `|H2| = 0.58`, phase −0.37 rad and coherence 0.862068966.
- `fra_audit.cpp` checks DSP corner cases with no arguments. In file mode it runs the sweep deconvolution and
  measures the response with a fixed gate. `live_sweep_audit.py` drives an engine sweep and gives that program
  the captured ring intervals. Its single argument is the absolute path to the compiled `fra_audit.exe`.

Build the standalone C++ checks from the repository root in a Visual Studio Developer PowerShell.

```powershell
$src = (Resolve-Path 'engine\src').Path
$archive = (Resolve-Path 'notes\framework\scripts_archive\fra').Path
$lib = Join-Path $env:LOCALAPPDATA 'soundcard-engine-build\msvc-release\engine_core.lib'
Push-Location $env:TEMP
cl /nologo /std:c++20 /EHsc /MD /I"$src" "$archive\stepped_pair_check.cpp" "$lib"
cl /nologo /std:c++20 /EHsc /MD /D_CRT_SECURE_NO_WARNINGS /I"$src" "$archive\fra_audit.cpp" "$lib"
Pop-Location
```

`records/loopback_probe/` contains the two exclusive acoustic runs, the shared/default run and the run with a
400 ms injected render stall. The common options were `--level -24 --queue-ms 20 --steps 20 --fmin 150 --fmax 9000
--noise-s 1.2`. The shared run used `--render-shared --capture-shared`. The stall run used
`--render-stall-at 4 --render-stall-ms 400`. All used the Surface built-in audio endpoints.
Each run's `stream-diagnostics.zip` holds its block logs and correlation curve.

`records/sweep_audit/` contains the gzip-compressed acoustic responses and the DSP diagnostic log from the earlier
swept-sine audit. The other records show the completed stepped-sine page and test output. The archive keeps plots,
curves and logs. Raw microphone samples and build products are omitted.
