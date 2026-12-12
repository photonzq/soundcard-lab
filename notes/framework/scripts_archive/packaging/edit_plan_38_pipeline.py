"""Plan Section 38.6: the Linux build pipeline run as BUILDING.md gives it, from a fresh clone of b45d814 on the test
machine's USB drive, in place of the sentence that the Linux check had not been repeated.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")
old = """Both checks pass on both systems; until the licence was chosen they reported its file missing (Section 38.4), and
the Windows check of the package with it passes in full. On Windows the three ways took
3.5 to 5.9 s from the start of the launcher to its end; on Linux 1.2 to 2.2 s. The check of the Linux archive after
the scrub of step 3 above was not repeated, because another session's engine was running on the test machine; the
change since the passing run touches only the text that HDF5 compiles in. All 17 check programs of the gateway pass
on the package build, with its static runtime and static HDF5."""
new = """Both checks pass in full on both systems, the program's licence included (Section 38.4). On Windows the three ways
took 3.5 to 5.9 s from the start of the launcher to its end; on Linux 1.2 to 2.2 s. All 17 check programs of the
gateway pass on the package build of each system, with its static runtime and static HDF5.

**The Linux pipeline from a clean start.** The Linux steps of `BUILDING.md` were run as written on the test machine
(Ubuntu 24.04, GCC 13.3), from a fresh clone of the commit b45d814, with the sources, the dependencies, the builds and
the logs all on a USB drive (`~/soundcard-deps` a link to an empty folder there, so that nothing was reused).
`packaging/build_deps_linux.sh` downloaded zlib and HDF5, matched both SHA-256 sums and built them in 65 s;
`packaging/build_package_linux.sh` built the programs and wrote `soundcardlab-0.1.0-b45d814-linux-x86_64.tar.gz`
(5.5 MB) in 109 s, with the version clean of uncommitted changes and no warning. None of the archive's 64 files holds
a folder of the build machine, the drive's mount point or the host's name: HDF5's source names read
`hdf5-1.14.6/src/H5A.c`, so the trimming holds through the linked folder. `packaging/package_check_linux.py` then
passed in full, and so did the 17 check programs of the gateway. One detail of running on a shared test machine: the
package check and `recorder_check` refuse to run while another engine runs there, as they must, and waited for an
engine left by another program."""
if s.count(old) != 1:
    sys.exit("paragraph not found")
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("framework_plan.md: Section 38.6 updated")
