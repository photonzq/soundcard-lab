### 178.8 The gateway's streams written with stdio: 455 kB less on Linux, 73 kB on Windows, nothing on Android

Section 178.7 found that most of the C++ runtime in the gateway's and the recorder's Android libraries is C++'s locales
and streams, and put them down to the six gateway sources that use `<fstream>` or `<sstream>`. The user asked to try
writing those with C's stdio on a branch and to measure the size, allowing small differences of behaviour, such as when
a file is flushed, so long as every feature works. It was built on the branch `stdio-streams` (a17a1aaa, on main
a259d160) and merged into main at the user's word as dd7f94ac, rebased onto e85cc0b6; main had changed only in its notes
since a259d160, so the code checked is the code merged.

- **What changed.** A small file layer, `gateway/src/file_io.h` and `file_io.cpp`, opens a file by its
  `std::filesystem::path` with `fopen` (with `_wfopen` of its wide name on Windows, so that a name beyond ASCII opens
  as it did with a stream of that path), closes it when it goes out of scope (`FilePtr`), and reads or writes a whole
  file (`read_whole_file`, `write_whole_file`). The 14 stream objects of the six sources go through it: the
  calibration's and the impedance sets' whole-file reads and writes (the impedance's two messages kept, a file that
  could not be opened and one not written in full), the impedance sets' listings, the recorder log's last 16 KiB read
  by `fseek` from its end (a shorter log from its start), the recording's HDF5 export and its zip download read in
  chunks by `fread`, and the Thiele-Small CSV built as a `std::string`. No source of the engine or the gateway uses a
  C++ stream afterwards.
- **The checks.** The Windows development build of a17a1aaa (`build.ps1 -RunChecks`, with the static HDF5) compiles
  with no warning and passes every check. Among them are those that reach the changed code: `calibration_check` (614
  checks), `impedance_check` (2204), `ts_params_check` (78, the CSV), `files_check` (528, a snapshot's zip, which goes
  through the recording's zip code), `recorder_check` (a recording's ZIP64 download and its HDF5 export) and
  `crash_report_check` (the reading of a recorder's log, `rec_log_reason`; the log's tail as read from the file has no
  check of its own). The Linux package and the Android libraries build from the same commit.
- **The sizes** (Table 409, Figure 521). On Linux the gateway is 455 kB smaller ($9.715 - 9.260 = 0.455$ MB) and the
  package's `.tar.gz` 163 kB ($7.456 - 7.293 = 0.163$ MB). On Windows `gateway.exe` is 73 kB smaller
  ($7.209 - 7.136 = 0.073$ MB) and the zip 35 kB ($6.424 - 6.389 = 0.035$ MB). On Android `libgateway.so` is 2.3 kB
  smaller ($9258408 - 9256096 = 2312$ bytes, stripped), and `librecorder.so` is the same to the byte. The engine, which
  compiles none of the six sources, and the recorder are unchanged on all three systems.
- **Why Android keeps them: libc++'s own `std::filesystem` uses a stream.** The linker of the NDK, asked which symbol
  made it take each part of the C++ runtime's archive (lld's `--why-extract`, on the Android gateway library of
  a17a1aaa), names the chain: `files_data.cpp`'s call of `std::filesystem::absolute` takes libc++'s `operations.cpp.o`,
  the runtime's implementation of `std::filesystem`'s operations, which refers to the vtable of `basic_ifstream`; that
  takes `ios.instantiations.cpp.o`, then `ios.cpp.o` (`ios_base`) and `locale.cpp.o`. The streams and the locales
  therefore stay in every Android library that uses `std::filesystem`'s operations, the gateway's and the recorder's,
  whatever the program's own code uses; the measured locale facets stay at 258.9 kB in both, and the streams go from
  82.0 to 80.0 kB in the gateway. Which of `operations.cpp.o`'s functions keeps them after the linker has removed
  unreachable code was not traced further. Section 178.7 put the recorder's locales and streams down to the six
  sources; on Android that was wrong, and the measurement here corrects it. On Linux, with GCC's `libstdc++` linked
  in, `std::filesystem` does not hold them in the same way: there the gateway loses 455 kB.
- **What it means for the cases of 178.7.** On Android, a runtime of the app's own (case D) would also hold the locales
  and streams for as long as the gateway and the recorder use `std::filesystem`'s operations; taking them out there
  would mean replacing those operations by the system's own calls (`stat`, `mkdir`, `opendir`, `rename`), which was
  not tried. On Windows and Linux the change stands by itself.

*Table 409. The programs before (main, 2005+a259d160) and after (branch `stdio-streams`, 2006+a17a1aaa) the gateway's
file and string streams were written with stdio, in MB (10^6 bytes): the package's programs as unpacked on Windows and
Linux (stripped by CPack on Linux), and the Android libraries as `build_android.sh` made them, stripped by
`llvm-strip --strip-all`; from `package_file_sizes.py` and `stdio_sizes_nuc.sh`.*

| Program or archive | Windows before | Windows after | Linux before | Linux after | Android before | Android after |
|---|---|---|---|---|---|---|
| gateway | 7.209 | 7.136 | 9.715 | 9.260 | 9.258 | 9.256 |
| recorder | 0.793 | 0.793 | 0.556 | 0.556 | 1.704 | 1.704 |
| engine | 1.032 | 1.032 | 0.986 | 0.986 | 1.182 | 1.182 |
| The package's archive | 6.424 (zip) | 6.389 (zip) | 7.456 (`.tar.gz`) | 7.293 (`.tar.gz`) | — | — |

![Figure 521](figures/framework_stdio_sizes.png)

*Figure 521. How much smaller each program and archive became when the gateway's streams were written with stdio
(Table 409): 455 kB of the Linux gateway, 163 kB of the Linux package, 73 kB of the Windows gateway and 35 kB of its
zip, and next to nothing on Android, where libc++'s own `std::filesystem` keeps the streams and the locales in the
libraries. Drawing: `scripts_archive/stdio_streams/fig_stdio_sizes.py`.*

The branch passes every check and keeps every feature that the checks reach; the user chose to merge it.
