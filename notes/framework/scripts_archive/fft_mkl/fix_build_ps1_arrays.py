"""build.ps1: the engine's and the gateway's CMake options kept as arrays. PowerShell gives a one-element array from an
if or a switch as a plain string, and += on a string joins the next options onto it as text: -Mkl on then reached
CMake as the one argument "-DENGINE_FFTW=OFF-DENGINE_MKL=ON -DMKL_ROOT=...", which set ENGINE_FFTW to a true value
(the engine was built with FFTW), and -Hdf5 off as "-DGATEWAY_HDF5=OFF-DGATEWAY_FFTW=...", which set GATEWAY_HDF5 to
a true value. Wrapped in @(...), each stays an array. Run from the repository's root."""
import pathlib

PAIRS = [
    ("""$gatewayOptions = switch ($mode) {
    "static"  { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=ON", "-DGATEWAY_ZLIB_STATIC=ON", "-DHDF5_ROOT=$depsHdf5",
                  "-DZLIB_ROOT=$depsZlib", "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded") }
    "shared"  { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=OFF") }
    "default" { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=OFF") }
    "off"     { @("-DGATEWAY_HDF5=OFF") }
}
""",
     """# @(...): PowerShell gives a one-element result as a plain string, onto which += would join the next options as text
$gatewayOptions = @(switch ($mode) {
    "static"  { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=ON", "-DGATEWAY_ZLIB_STATIC=ON", "-DHDF5_ROOT=$depsHdf5",
                  "-DZLIB_ROOT=$depsZlib", "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded") }
    "shared"  { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=OFF") }
    "default" { @("-DGATEWAY_HDF5=ON", "-DGATEWAY_HDF5_STATIC=OFF") }
    "off"     { @("-DGATEWAY_HDF5=OFF") }
})
"""),
    ("""$engineOptions = if ($Fftw -eq "on") { @("-DENGINE_FFTW=ON", "-DFFTW3_ROOT=$depsFftw", $staticRuntime) } else { @("-DENGINE_FFTW=OFF") }
""",
     """$engineOptions = @(if ($Fftw -eq "on") { @("-DENGINE_FFTW=ON", "-DFFTW3_ROOT=$depsFftw", $staticRuntime) } else { @("-DENGINE_FFTW=OFF") })
"""),
]

p = pathlib.Path("build.ps1")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
for old, new in PAIRS:
    if s.count(old) != 1:
        raise SystemExit(f"found {s.count(old)} times:\n{old}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("build.ps1:", len(PAIRS), "edits")
