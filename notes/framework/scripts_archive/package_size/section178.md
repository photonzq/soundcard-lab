## 178. What each program of the release carries: FFTW three times, HDF5 once, and the ways to ship it smaller

The user asked whether `fft_wisdom` shares much of its code with the engine and the gateway, and whether FFTW and the
other large libraries should go into shared libraries instead of being linked into each program, to make the release
smaller. This section measures what each program of the Windows package carries, library by library, from the linker's
own maps, compares the Linux package, and sets out the ways to make the release smaller, as cases with what each saves
and what it costs. Nothing in the code or the packaging changed.

### 178.1 FFTW is in three programs, HDF5 in one: measured from the linker's maps

`scripts_archive/package_size/relink_with_map.ps1` takes the link commands of the Windows package build
(`packaging/build_package_windows.cmd`'s folder, at version 1972+3e8ceef9) for `engine.exe`, `fft_wisdom.exe` and
`gateway.exe`, and runs them again with the linker's map (`/MAP`) into a folder of its own, the build's programs left as
they were. `size_by_library.py` reads every symbol of each map with its section, offset and library, takes a symbol's
size as the distance to the next symbol of its section, and sums by library; the uninitialized data (`.bss`), which
takes no room in the file, is left out, and the unwind tables without symbols count with the headers as the rest. The
sums come within 0.6 % of each file's size. The compressed sizes are those of the members of the package's own zip.

*Table 406. What each program of the Windows package at version 1972+3e8ceef9 carries, in MB, from the linker's maps
(`size_by_library.py`), with each program's compressed size in the package's zip and its size in the Linux package of
the same commit (stripped). The rest holds the JSON library, the web server, zlib and zlib-ng, the unwind tables and
the headers.*

| Program | File | FFTW | HDF5 | Its own code | C and C++ runtime | The rest | In the zip | Linux file |
|---|---|---|---|---|---|---|---|---|
| `engine` | 3.36 | 2.15 | — | 0.83 | 0.29 | 0.09 | 1.42 | 3.35 |
| `fft_wisdom` | 2.45 | 2.15 | — | 0.03 | 0.21 | 0.06 | 0.99 | 2.40 |
| `gateway` | 9.40 | 2.15 | 2.48 | 3.64 | 0.53 | 0.61 | 4.06 | 11.94 |
| `recorder` | 0.79 | — | — | not mapped | not mapped | — | 0.36 | 0.56 |
| `soundcardlab` (the launcher) | 0.30 | — | — | not mapped | not mapped | — | 0.13 | — |

![Figure 519](figures/framework_program_sizes.png)

*Figure 519. What each of the three Windows programs that link FFTW carries, from the linker's maps (Table 406): the
same 2.15 MB of FFTW in each, HDF5 in the gateway alone, and `fft_wisdom`'s own code a sliver beside its FFTW. Limited:
42 % of these three programs' bytes are three copies of one library. Drawing:
`scripts_archive/package_size/fig_program_sizes.py`.*

- **`fft_wisdom` is FFTW with a few lines around it.** Of its 2.45 MB, FFTW is 2.15 MB (88 %), its own code 25 kB and
  the runtime 0.21 MB. FFTW's planner names every codelet it may choose, so a program that plans takes nearly all of
  FFTW, whatever lengths it measures: the three copies are the same 2.15 MB to within 3 kB.
- **The three copies make 42 % of the three programs.** The copies, 2.148, 2.149 and 2.146 MB, come to 6.44 MB of the
  three programs' $3.36 + 2.45 + 9.40 = 15.21$ MB, $6.44/15.21 = 0.42$.
- **HDF5 is in the gateway alone,** 2.48 MB, and zlib-ng (0.08 MB) and zlib (0.04 MB) with it; nothing else is
  repeated but the C and C++ runtime, 0.21 to 0.53 MB in each program, as Section 38.3 chose so that the package needs
  no Visual C++ Redistributable.
- **The download.** The zip is 8.17 MB, of which the programs take 6.96 MB and the pages 1.08 MB. A zip compresses each
  file alone, so each copy of FFTW costs its full compressed size, about $0.88 \times 0.99 = 0.87$ MB, taken as FFTW's
  share of `fft_wisdom`'s compressed size. On Linux, whose programs are already stripped, the `.tar.gz` is 9.47 MB;
  gzip's 32 kB window does not reach from one program to the next either.

### 178.2 A shared library pays only for a library that more than one program links

A shared library holds the whole library once, where a static link copies into each program only what it uses. It
therefore saves where several programs link the same library and the copies are large, and costs where one program
uses part of a library:

- **FFTW** is in three programs and each takes nearly all of it, so a shared `fftw3.dll` (Windows) or `libfftw3.so.3`
  (Linux) would hold about the 2.15 MB once. On Windows the shared library carries its own copy of the static runtime,
  about the 0.21 MB that `fft_wisdom` carries, so the programs would shrink by about
  $2 \times 2.15 - 0.21 = 4.09$ MB, from 16.30 MB to about 12.2 MB with the recorder and the launcher, and the zip by
  about $2 \times 0.87 - 0.09 = 1.65$ MB, to about 6.5 MB, the 0.09 MB being that runtime compressed at
  `fft_wisdom`'s ratio, $0.21 \times 0.99/2.45$.
- **HDF5** is in the gateway alone, so a shared HDF5 would replace the 2.48 MB the gateway takes with the whole library,
  the parts the gateway does not use included: the package would grow.
- **zlib and zlib-ng** are in the gateway alone and small.
- **The C and C++ runtime** is in every program. Linked dynamically (`/MD`), the programs would need the Visual C++
  runtime beside them: `msvcp140.dll`, `vcruntime140.dll` and `vcruntime140_1.dll`, 0.65, 0.18 and 0.05 MB as this
  PC's copies weigh, 0.88 MB together, against the 1.04 MB that the three mapped programs carry now; a few hundred kB
  at best, against Section 38.3's rule that the package needs nothing installed beside it.

What a shared FFTW needs before it can work:

1. **The wisdom file crosses no runtime.** `fft.cpp` opens the wisdom file with its own runtime (`open_utf8`, which
   takes `_wfopen` on Windows so that a path outside the ANSI code page opens) and hands the `FILE*` to
   `fftw_import_wisdom_from_file` and `fftw_export_wisdom_to_file` (lines 255, 280 and 460). On Windows each program
   and a shared FFTW built with the static runtime have runtimes of their own, and a `FILE*` of one means nothing to the
   other. Either the program reads the file itself and hands FFTW the text (`fftw_import_wisdom_from_string`), and
   writes the text FFTW exports (`fftw_export_wisdom_to_string`), freed by the deallocator FFTW's manual names for it;
   or, simpler, the shared library holds the program's FFT layer too, so that the file is opened and handed to FFTW
   under one runtime (Section 178.4). The arrays are already allocated and freed by FFTW itself (`fftw_alloc_real`,
   `fftw_free`).
2. **The library built and shipped.** `packaging/build_deps_windows.cmd` and `build_deps_linux.sh` would build FFTW
   3.3.10 as a shared library with the instruction sets they use now, with the static runtime on Windows; the package
   would put `fftw3.dll` beside the programs in `bin/`, where Windows looks first, and `libfftw3.so.3` beside them on
   Linux, found through the programs' run path (`$ORIGIN`).
3. **The checks** that look into the package (`package_check_linux.py` and the Windows package's checks) would find
   the library; the licence notices stay as they are, since FFTW's GPL covers the program whether it is linked in or
   loaded.
4. **Speed** stays: the same codelets and the same plans, one indirect call more per transform.

### 178.3 The other ways, and the cases

- **`fft_wisdom` as a mode of the engine.** The engine already holds FFTW and the wisdom code (`fft.cpp`); measuring
  the plans could be `engine --fft-wisdom` instead of a program of its own, and the launcher, which starts
  `fft_wisdom` on both systems (`run_fft_wisdom` in `launcher.cpp`), would start the engine that way. This removes 2.45
  MB from the programs and 0.99 MB from the zip, with no shared library; the gateway keeps its copy.
- **The gateway without FFTW** (pocketfft, as the engine has without FFTW) would remove the gateway's copy, but the
  gateway transforms in many places: the stepped sine's and the sweeps' computations, the filter designs and the input
  filters, the decay views, the delay estimate and the spectra it computes itself. They would run on a slower
  transform; not proposed.
- **A solid archive.** An archive compressed as one stream finds the second and third copies of FFTW in the first: the
  four programs take 3.75 MB compressed together with LZMA against 5.17 MB compressed one by one, and the whole Windows
  package 4.59 MB as a `.tar.xz` against the zip's 8.17 MB; the Linux package 6.33 MB as a `.tar.xz` against 9.47 MB as
  a `.tar.gz`. The installed size does not change, and nothing in the code. `.tar.xz` unpacks with `tar` on every Linux
  system; on Windows the zip is what File Explorer surely opens, and whether the user's Windows opens a `.tar.xz` or a
  `.7z` by itself has to be checked before choosing either.

*Table 407. The ways to make the release smaller, with the programs' size on Windows (16.30 MB now, the recorder and
the launcher included) and the download, estimated from Table 406 and the compression measured in Section 178.1.*

| Case | What changes | Programs (MB) | Download (MB) | What it costs |
|---|---|---|---|---|
| Now | — | 16.30 | 8.17 (zip) | — |
| A, FFTW shared | One library of FFTW with the program's FFT layer (`fft.cpp`, Section 178.4) for the engine, the gateway and `fft_wisdom` | about 12.2 | about 6.5 (zip) | The library built on both systems, its functions exported and FFTW's hidden; the package and its checks |
| B, `fft_wisdom` in the engine | `engine --fft-wisdom`, started by the launcher | 13.88 | 7.17 (zip) | The launcher's start of it and the notes that name it |
| A and B | Both | about 11.9 | about 6.4 (zip) | Both |
| C, the gateway without FFTW | pocketfft in the gateway | 14.15 | about 7.3 (zip) | Slower transforms in many of the gateway's computations |
| D, a solid archive | `.tar.xz` for Linux; `.tar.xz` or `.7z` for Windows if Windows opens it | 16.30 | 4.59 Windows, 6.33 Linux | Nothing in the code; on Windows, what its own unpacker takes |
| HDF5 shared | — | larger | larger | Not proposed: one program uses it |

The cases for the user: B alone is the smallest change, a third of A's saving with no shared library; A takes out
the most and needs the wisdom read and written as text first; D shrinks the download most and changes nothing in the
programs, and goes with any of them; on Linux D has no drawback. HDF5 stays linked in.

### 178.4 The shared library can hold the program's FFT layer with FFTW, and the wisdom stays inside it

The user then asked whether the shared library could read the wisdom itself and hold the program's own code, the shared
code in particular, rather than FFTW alone. It can, and the FFT layer is where the boundary already is:

- **`fft.h` is already a boundary between runtimes.** It includes only `<cstdint>`; its plans are opaque handles made
  and destroyed by the layer (`fft_real_create` and `fft_real_destroy`, `fft_reald_create` and `fft_reald_destroy`);
  the arrays are the caller's, passed as pointers; errors and paths are written into buffers the caller gives
  (`fft_planning_configure`, `fft_default_wisdom_path`); and the backend's name is a string the layer keeps
  (`fft_backend_text`). No object of the C++ library and no memory of one runtime passes to the other. Only `fft.cpp`
  calls FFTW: a library of `fft.cpp` with FFTW linked into it exports the functions of `fft.h` and keeps FFTW's own
  names hidden, and the wisdom file is opened with the library's runtime and handed to FFTW within it, as now within
  each program. The wisdom then needs no change of format or of call.
- **Its console lines come from the library's own output.** `fft_measure_lengths` and the wisdom's warnings print with
  `printf` (lines 251, 260, 333 and 492 to 502 of `fft.cpp`). In a library with a runtime of its own those lines go
  through its own buffer, so that each has to be flushed when written, as lines 335, 496 and 502 already are, for its
  order with the program's own lines to hold where the launcher passes both on.
- **The other code the engine and the gateway share is small.** The gateway compiles five of the engine's sources
  (`ENGINE_SHARED` in `gateway/CMakeLists.txt`): `fft.cpp`, `crash_report.cpp` (6 kB in each program), `db_levels.cpp`
  and `db_levels_log.cpp` (under 0.4 kB each) and the shared-memory access (`shm_win.cpp`, 1 kB); the JSON library is
  in the gateway alone, as the linker leaves it out of the engine. Apart from the FFT layer they come to under 10 kB a
  program, against the runtime that a library built with the static runtime carries, about 0.21 MB, as `fft_wisdom`'s
  share shows: a library of them would grow the package.
- **The saving stays case A's.** The library would hold FFTW's 2.15 MB, the layer's few tens of kB and its runtime,
  and the programs would lose their copies: about 4.1 MB, and about 1.65 MB of the zip, with `fft_wisdom` left as its
  25 kB of code and its runtime, or folded into the engine (case B).
- **What it needs.** A library target of `fft.cpp` with FFTW, the functions of `fft.h` marked for export (a macro
  that is `__declspec(dllexport)` when building it on Windows and visible on Linux, where the rest is built hidden);
  the static FFTW of the dependency folder, position-independent on Linux; the library beside the programs in `bin/`
  (Windows looks in the program's folder first; on Linux the programs' run path `$ORIGIN`); and the checks that link
  `engine_core` linking it too, or the static layer kept for them. The Android build, which has no FFTW, keeps the
  layer linked in.
- **One runtime instead, as a further step.** With the dynamic runtime (`/MD`) in every program and the library, the
  Visual C++ runtime's three files beside them (0.88 MB, Section 178.2) would replace the runtime copies (1.04 MB in
  the three mapped programs, more with the recorder and the launcher), and objects of the C++ library could then cross
  the boundary; but the gain is a few hundred kB, and Section 38.3 chose the static runtime so that nothing is needed
  beside the programs.

### 178.5 One interface for every FFT library, and what is left of `fft_wisdom`

The user then asked whether such a library would make it easier to swap in other FFT libraries behind one interface,
a library that needs no wisdom doing nothing when planning is configured, and whether `fft_wisdom` would still be
needed as a program of its own.

- **The interface exists already.** `fft.h` is the same for every double-precision backend the program has: FFTW,
  oneMKL (Section 94), PFFFT with pocketfft for the other lengths (Android) and pocketfft, chosen today when the
  programs are built (`SCM_FFTW`, `SCM_MKL`, `SCM_PFFFT`), and it already says what a backend without wisdom does:
  `fft_planning_configure` and `fft_measure_lengths` do nothing, `fft_reald_create_reused` makes a plan at once, and
  `fft_backend_text` names the backend for the programs' start lines. The single-precision transform is pocketfft in
  every build. The backends agree to within a few units of the last bit (Section 73), which the checks allow for.
- **What the shared library adds is that the choice moves out of the programs.** Every backend's library would export
  the same functions of `fft.h`, so that the programs, built once, run with whichever library lies in `bin/`: a package
  with FFTW (about 2.4 MB with its runtime), one with pocketfft alone (the layer, pocketfft's code and the runtime, a
  few hundred kB, mostly the runtime, an estimate) or a build with oneMKL, whose own libraries take about 283 MB
  (Section 94) and so stay a build option rather than a package's. A further library, such as one of the permissive
  libraries with NEON kernels for ARM boards of Section 158, would be one more build of the layer and not a change of
  the programs. A package that ships no FFTW carries none of FFTW's GPL.
- **Swapped by the file or chosen at the start.** The simple form ships one library under one name, and the package
  build decides which. A program could also choose at its start (`--fft-backend`), loading the named library and
  taking its functions through a table, and fall back to pocketfft when that library is missing; that is more code in
  every program and a check for each library, for a choice the user would seldom make while the program runs. Either
  way the library would answer a version of the interface (a function returning it), so that a program refuses a
  library of another version instead of calling it wrongly.
- **The measurement is still needed, the program not.** With FFTW the plans must still be measured before the engine
  and the gateway plan, for the reason of Section 98: a measurement in a running program holds what waits for the
  planner, up to about 12 s at 524 288 points. It must run in a process of its own that the launcher can stop at once
  and that loads the same library as the engine, since FFTW's wisdom holds plans of that build. Three ways keep that:
  `fft_wisdom` as it is, after case A only its 25 kB of code and its runtime, about 0.25 MB; the engine started with a
  mode that measures and ends (`engine --fft-wisdom`, case B), the same separate process with no program of its own;
  or the launcher measuring in its own process, which it cannot then stop in the middle of a length, since FFTW's
  planner returns only when the length is measured. With a backend that needs no wisdom, `fft_measure_lengths` does
  nothing and the step ends at once, so the launcher can run it whatever the library is and need not know which.
- **The recommendation, with these answers.** One library of the FFT layer with FFTW (case A as Section 178.4 has
  it), swapped by the file the package ships, and the measurement as a mode of the engine (case B), started by the
  launcher and the start scripts as `fft_wisdom` is now. The programs then carry no FFT library of their own, the
  package has no `fft_wisdom`, and another FFT library is one more build of one library.

