"""build.ps1 and build.sh: -Mkl on|off (--mkl) and -MklDir (--mkl-dir), oneMKL instead of FFTW for the double-precision
transforms (framework_plan.md, Section 94; the user's choice: possible, FFTW still the default, MKL dynamically linked,
its DLLs copied beside the programs for the checks). off by default; on leaves FFTW out and refuses -Fftw on; the
build-info line names oneMKL and its version (mkl_version.h). Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("build.ps1", [
    ("""alone). A program that links one of them uses the static C runtime, as the libraries do.

.PARAMETER Preset
""",
     """alone). A program that links one of them uses the static C runtime, as the libraries do.

oneMKL instead of FFTW (BUILDING.md, "oneMKL instead of FFTW"): -Mkl on links oneMKL's single dynamic library mkl_rt
from -MklDir (default mkl\\ in -DepsDir, where conda's mkl-devel is installed) and copies the DLLs it loads beside the
programs, so that they and the checks start from the build folders; FFTW is then left out. off (the default) leaves
oneMKL out. A build folder keeps the choice until another build changes it.

.PARAMETER Preset
"""),
    (""".PARAMETER DepsDir
""",
     """.PARAMETER Mkl
off (default) or on, as above.

.PARAMETER MklDir
oneMKL's folder for -Mkl on (default: mkl\\ in -DepsDir): a conda prefix holding mkl-devel, or an install of oneMKL.

.PARAMETER DepsDir
"""),
    (""".\\build.ps1 -Preset msvc-debug -Hdf5 off
""",
     """.\\build.ps1 -Preset msvc-debug -Hdf5 off
.\\build.ps1 -Mkl on -RunChecks
"""),
    ("""    [ValidateSet("auto", "on", "off")][string]$ZlibNg = "auto",
""",
     """    [ValidateSet("auto", "on", "off")][string]$ZlibNg = "auto",
    [ValidateSet("off", "on")][string]$Mkl = "off",
    [string]$MklDir = "",
"""),
    ("""if ($Fftw -eq "auto") { $Fftw = if (Test-Path $depsFftw) { "on" } else { "off" } }
""",
     """$mklRoot = if ($MklDir) { $MklDir } else { Join-Path $DepsDir "mkl" }
if ($Mkl -eq "on") {
    if ($Fftw -eq "on") { Fail "-Mkl on and -Fftw on: the double-precision transform is one or the other; -Mkl on leaves FFTW out." }
    $Fftw = "off"
    $mklHeader = @("Library\\include\\mkl_dfti.h", "include\\mkl_dfti.h") | ForEach-Object { Join-Path $mklRoot $_ } | Where-Object { Test-Path $_ }
    if (-not $mklHeader) { Fail "-Mkl on needs oneMKL's development files in $mklRoot`: install conda's mkl-devel there (BUILDING.md, 'oneMKL instead of FFTW'), or give -MklDir." }
}
if ($Fftw -eq "auto") { $Fftw = if (Test-Path $depsFftw) { "on" } else { "off" } }
"""),
    ("""$gatewayOptions += if ($ZlibNg -eq "on") { @("-DGATEWAY_ZLIBNG=ON", "-Dzlib-ng_ROOT=$depsZlibNg") } else { @("-DGATEWAY_ZLIBNG=OFF") }
""",
     """$gatewayOptions += if ($ZlibNg -eq "on") { @("-DGATEWAY_ZLIBNG=ON", "-Dzlib-ng_ROOT=$depsZlibNg") } else { @("-DGATEWAY_ZLIBNG=OFF") }
$engineOptions += if ($Mkl -eq "on") { @("-DENGINE_MKL=ON", "-DMKL_ROOT=$mklRoot") } else { @("-DENGINE_MKL=OFF") }
$gatewayOptions += if ($Mkl -eq "on") { @("-DGATEWAY_MKL=ON", "-DMKL_ROOT=$mklRoot") } else { @("-DGATEWAY_MKL=OFF") }
"""),
    ("""        Fail "$exe cannot start: Windows did not find a DLL it needs. With -Hdf5 shared, put the HDF5 DLLs' folder on the PATH; or build with -Hdf5 static or -Hdf5 off."
""",
     """        Fail "$exe cannot start: Windows did not find a DLL it needs. With -Hdf5 shared, put the HDF5 DLLs' folder on the PATH; or build with -Hdf5 static or -Hdf5 off. With -Mkl on, the build copies oneMKL's DLLs from $mklRoot beside the programs: see that they are there."
"""),
    ("""$zlibNgVersion = if ($ZlibNg -eq "on") { FileVersion (Join-Path $depsZlibNg "include\\zlib-ng.h") '#define ZLIBNG_VERSION "([^"]+)"' } else { $null }
""",
     """$zlibNgVersion = if ($ZlibNg -eq "on") { FileVersion (Join-Path $depsZlibNg "include\\zlib-ng.h") '#define ZLIBNG_VERSION "([^"]+)"' } else { $null }
# oneMKL's version as its header records it (mkl_version.h: __INTEL_MKL__, _MINOR__, _UPDATE__)
$mklVersionH = @("Library\\include\\mkl_version.h", "include\\mkl_version.h") | ForEach-Object { Join-Path $mklRoot $_ } | Where-Object { Test-Path $_ } | Select-Object -First 1
$mklVersion = if ($Mkl -eq "on" -and $mklVersionH) { (@("__INTEL_MKL__", "__INTEL_MKL_MINOR__", "__INTEL_MKL_UPDATE__") | ForEach-Object { FileVersion $mklVersionH "#define $_ +(\\d+)" }) -join "." } else { $null }
$fftText = if ($Fftw -eq 'on') { "FFTW, static$(if ($fftwVersion) { ", version $fftwVersion" })" } elseif ($Mkl -eq 'on') { "oneMKL, dynamic (mkl_rt, its DLLs beside the programs)$(if ($mklVersion) { ", version $mklVersion" })" } else { 'pocketfft' }
"""),
    ("""        "fft: $(if ($Fftw -eq 'on') { "FFTW, static$(if ($fftwVersion) { ", version $fftwVersion" })" } else { 'pocketfft' })"
""",
     """        "fft: $fftText"
"""),
])

edit("build.sh", [
    ("""#   ./build.sh [--preset linux-release] [--hdf5 auto|static|shared|off] [--fftw auto|on|off] [--zlib-ng auto|on|off]
#              [--deps DIR] [--checks] [--run-checks] [--fresh]
""",
     """#   ./build.sh [--preset linux-release] [--hdf5 auto|static|shared|off] [--fftw auto|on|off] [--zlib-ng auto|on|off]
#              [--mkl off|on] [--mkl-dir DIR] [--deps DIR] [--checks] [--run-checks] [--fresh]
"""),
    ("""# there (packaging/build_deps_linux.sh builds both), on requires it, off leaves it out (pocketfft; the zero-run coding
# alone).
#
""",
     """# there (packaging/build_deps_linux.sh builds both), on requires it, off leaves it out (pocketfft; the zero-run coding
# alone).
#
# oneMKL instead of FFTW (BUILDING.md, "oneMKL instead of FFTW"): --mkl on links oneMKL's single dynamic library mkl_rt
# from --mkl-dir (default mkl/ in --deps, where conda's mkl-devel is installed); the programs find it through the build's
# run path. FFTW is then left out. off (the default) leaves oneMKL out.
#
"""),
    ("""        -h|--help) sed -n '2,31p' "$0" | sed 's/^# \\{0,1\\}//'; exit 0 ;;
""",
     """        -h|--help) sed -n '2,33p' "$0" | sed 's/^# \\{0,1\\}//'; exit 0 ;;
"""),
    ("""zng=auto
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
""",
     """zng=auto
mkl=off
mkl_dir=""
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
"""),
    ("""        --zlib-ng) [ $# -ge 2 ] || fail "--zlib-ng needs auto, on or off"; zng=$2; shift 2 ;;
""",
     """        --zlib-ng) [ $# -ge 2 ] || fail "--zlib-ng needs auto, on or off"; zng=$2; shift 2 ;;
        --mkl) [ $# -ge 2 ] || fail "--mkl needs off or on"; mkl=$2; shift 2 ;;
        --mkl-dir) [ $# -ge 2 ] || fail "--mkl-dir needs a folder"; mkl_dir=$2; shift 2 ;;
"""),
    ("""case "$zng" in auto|on|off) ;; *) fail "--zlib-ng takes auto, on or off, not $zng" ;; esac
""",
     """case "$zng" in auto|on|off) ;; *) fail "--zlib-ng takes auto, on or off, not $zng" ;; esac
case "$mkl" in off|on) ;; *) fail "--mkl takes off or on, not $mkl" ;; esac
"""),
    ("""# ---- FFTW and zlib-ng -----------------------------------------------------------------------------------------------
if [ "$fftw" = auto ]; then if [ -d "$deps/fftw" ]; then fftw=on; else fftw=off; fi; fi
""",
     """# ---- FFTW and zlib-ng -----------------------------------------------------------------------------------------------
[ -n "$mkl_dir" ] || mkl_dir=$deps/mkl
if [ "$mkl" = on ]; then
    [ "$fftw" = on ] && fail "--mkl on and --fftw on: the double-precision transform is one or the other; --mkl on leaves FFTW out."
    fftw=off
    [ -f "$mkl_dir/include/mkl_dfti.h" ] || fail "--mkl on needs oneMKL's development files in $mkl_dir: install conda's mkl-devel there (BUILDING.md, 'oneMKL instead of FFTW'), or give --mkl-dir."
fi
if [ "$fftw" = auto ]; then if [ -d "$deps/fftw" ]; then fftw=on; else fftw=off; fi; fi
"""),
    ("""if [ "$zng" = on ]; then gw_opts="$gw_opts -DGATEWAY_ZLIBNG=ON -Dzlib-ng_ROOT=$deps/zlib-ng"; else gw_opts="$gw_opts -DGATEWAY_ZLIBNG=OFF"; fi
""",
     """if [ "$zng" = on ]; then gw_opts="$gw_opts -DGATEWAY_ZLIBNG=ON -Dzlib-ng_ROOT=$deps/zlib-ng"; else gw_opts="$gw_opts -DGATEWAY_ZLIBNG=OFF"; fi
if [ "$mkl" = on ]; then
    eng_opts="$eng_opts -DENGINE_MKL=ON -DMKL_ROOT=$mkl_dir"
    gw_opts="$gw_opts -DGATEWAY_MKL=ON -DMKL_ROOT=$mkl_dir"
else
    eng_opts="$eng_opts -DENGINE_MKL=OFF"
    gw_opts="$gw_opts -DGATEWAY_MKL=OFF"
fi
"""),
    ("""        if [ "$fftw" = on ]; then echo "fft: FFTW, static$( [ -n "$fv" ] && printf ', version %s' "$fv")"; else echo "fft: pocketfft"; fi
""",
     """        # oneMKL's version as its header records it (mkl_version.h)
        mv=""; mh="$mkl_dir/include/mkl_version.h"
        [ "$mkl" = on ] && [ -f "$mh" ] && mv=$(for k in __INTEL_MKL__ __INTEL_MKL_MINOR__ __INTEL_MKL_UPDATE__; do
            sed -n "s/^#define $k  *\\([0-9]*\\).*/\\1/p" "$mh" | head -n 1; done | paste -sd. -)
        if [ "$fftw" = on ]; then echo "fft: FFTW, static$( [ -n "$fv" ] && printf ', version %s' "$fv")"
        elif [ "$mkl" = on ]; then echo "fft: oneMKL, dynamic (mkl_rt through the run path)$( [ -n "$mv" ] && printf ', version %s' "$mv")"
        else echo "fft: pocketfft"; fi
"""),
])
