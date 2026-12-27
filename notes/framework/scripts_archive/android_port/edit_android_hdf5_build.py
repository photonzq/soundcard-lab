"""One-off edit, kept in the archive (plan Section 159.43; its anchor for build_android.sh's comment left the line's
sentence on the mDNS announcement after it, which was re-wrapped by hand): HDF5 in the Android build, as the user chose with Android's
own zlib. The gateway's Android preset turns GATEWAY_HDF5 and GATEWAY_HDF5_STATIC on and names HDF5's package
(HDF5_DIR, under the install folder of packaging/build_deps_android.sh); build_android.sh checks for that package
before it configures and says how to build it, and its comment says HDF5 is in. Writes nothing unless every anchor
occurs once. Run from the repository root."""
import sys
from pathlib import Path

EDITS = {
    "gateway/CMakePresets.json": [
        ('''        "SCM_MDNS": "ON",
        "GATEWAY_HDF5": "OFF",''',
         '''        "SCM_MDNS": "ON",
        "GATEWAY_HDF5": "ON",
        "GATEWAY_HDF5_STATIC": "ON",
        "HDF5_DIR": "$env{HOME}/soundcard-deps/install-android/hdf5/cmake",'''),
    ],
    "build_android.sh": [
        ('''# FFTW, zlib-ng and HDF5 stay out (PFFFT for its lengths and pocketfft for the others, framework_plan.md, Section
# 159.34; raw, WAV and RF64 recordings).''',
         '''# FFTW and zlib-ng stay out (PFFFT for its lengths and pocketfft for the others, framework_plan.md, Section 159.34).
# HDF5 is in, the static HDF5 that packaging/build_deps_android.sh builds into ~/soundcard-deps/install-android with
# Android's own zlib (Sections 159.41 and 159.43); run that script once first.'''),
        ('''if [ $checks = 1 ]; then
    build engine all diagnostics''',
         '''# HDF5 for Android (packaging/build_deps_android.sh), which the gateway's preset finds through HDF5_DIR
hdf5_package=$HOME/soundcard-deps/install-android/hdf5/cmake/hdf5-config.cmake
[ -f "$hdf5_package" ] || fail "HDF5 for Android is not built ($hdf5_package is missing): run packaging/build_deps_android.sh once, then this script again."
if [ $checks = 1 ]; then
    build engine all diagnostics'''),
    ],
}

texts = {}
for name, edits in EDITS.items():
    p = Path(name)
    t = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in t else "\n"
    s = t.replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{name}: anchor not found once: {old[:60]}")
        s = s.replace(old, new)
    texts[p] = s.replace("\n", nl)
for p, s in texts.items():
    p.write_bytes(s.encode("utf-8"))
print("edited:", ", ".join(str(p) for p in texts))
