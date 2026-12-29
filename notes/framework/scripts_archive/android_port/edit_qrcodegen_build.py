"""Carries Project Nayuki's QR Code generator (android/third_party/qrcodegen, release v1.8.0) into the Android build:
build_apk.sh compiles its Java sources beside the app's; packaging/web_licenses.cmake puts its licence among the APK's
licences (FOR_ANDROID) as QR-Code-generator-LICENSE.txt, with an entry in the pages' README.txt that only the Android
copy gets, since the packages carry licenses/README.txt unchanged; and android_main_screen.md records the encoder as
carried and the lock icon's message, the user's request. Every anchor must occur once, else nothing is written; line
endings kept. Run from the repository's root: python <this script>
"""
import sys
from pathlib import Path

EDITS = {
    "android/build_apk.sh": [
        ("""echo "== the Java classes"
# Java 8's language level, which d8 turns into code for API 28; android.jar takes the JDK's own classes' place.
javac -source 8 -target 8 -bootclasspath "$platform" -encoding UTF-8 -Xlint:-options -d "$work/classes" \\
    $(find "$here/src" -name '*.java' | sort)""",
         """echo "== the Java classes"
# Java 8's language level, which d8 turns into code for API 28; android.jar takes the JDK's own classes' place. The
# app's sources and, beside them, the QR Code generator's (third_party/qrcodegen, notes/framework/android_main_screen.md).
javac -source 8 -target 8 -bootclasspath "$platform" -encoding UTF-8 -Xlint:-options -d "$work/classes" \\
    $(find "$here/src" "$here/third_party/qrcodegen" -name '*.java' | sort)"""),
    ],
    "packaging/web_licenses.cmake": [
        ("""    scm_licence_files(pairs "${src}" ${with_hdf5} ${with_fftw} ${with_zlibng} ${with_asio} ${with_pffft} ${with_zlib})
    file(REMOVE_RECURSE "${dest}")""",
         """    scm_licence_files(pairs "${src}" ${with_hdf5} ${with_fftw} ${with_zlibng} ${with_asio} ${with_pffft} ${with_zlib})
    if(for_android)  # the app's own Java code carries the QR Code generator (android/third_party/qrcodegen)
        list(APPEND pairs "${src}/android/third_party/qrcodegen/LICENSE.txt|QR-Code-generator-LICENSE.txt")
    endif()
    file(REMOVE_RECURSE "${dest}")"""),
        ("""        string(REPLACE "the HDF5 exports, linked into the gateway and the\\nHDF5-COPYING_LBNL.txt   recorder; the second"
                       "the HDF5 exports, linked into the gateway; the\\nHDF5-COPYING_LBNL.txt   second" text "${text}")""",
         """        string(REPLACE "the HDF5 exports, linked into the gateway and the\\nHDF5-COPYING_LBNL.txt   recorder; the second"
                       "the HDF5 exports, linked into the gateway; the\\nHDF5-COPYING_LBNL.txt   second" text "${text}")
        # the QR Code generator, which the app alone carries, after the last entry of the list of components
        string(REPLACE "maps of the spectrogram and of the persistence pictures.\\n"
                       "maps of the spectrogram and of the persistence pictures.\\nQR-Code-generator-LICENSE.txt\\n                        Project Nayuki's QR Code generator 1.8.0 (MIT licence): the QR code of the pages' address\\n                        in the app.\\n"
                       text "${text}")"""),
    ],
    "notes/framework/android_main_screen.md": [
        ("""| Network and port | Two editable fields while stopped. Show a compact locked summary of the active binding and port during operation. Retain the requested values for the next start. |""",
         """| Network and port | Two editable fields while stopped. Show a compact locked summary of the active binding and port during operation, with a lock icon; a tap on the lock shows a short message that the engine must be stopped, and started again, to change them (the user's request). Retain the requested values for the next start. |"""),
        ("""Android licences that `packaging/web_licenses.cmake` writes, with its entry in the pages' README.""",
         """Android licences that `packaging/web_licenses.cmake` writes, with its entry in the pages' README. That is now
done: the four files are in `android/third_party/qrcodegen/` with their licence and provenance (its `README.md`),
`build_apk.sh` compiles them, and the APK's licences carry `QR-Code-generator-LICENSE.txt` with an entry that only the
Android copy of the README gets, since the packages carry `licenses/README.txt` unchanged."""),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != 1:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:70]!r}")
        data = data.replace(o, n)
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)
