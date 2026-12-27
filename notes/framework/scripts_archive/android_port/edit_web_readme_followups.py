"""One-off edits, kept in the archive (plan Section 159.47), run after edit_web_readme_per_build.py: pocketfft's second
line in the APK's README shortened to the width of 120 ("that" left out), and android/build_apk.sh's licences call given
-DFOR_ANDROID=ON with its comment. (The app's name in place of the launcher and HDF5 linked into the gateway only were
written into scm_web_readme by hand.) Run from the repository root."""
from pathlib import Path


def edit(path, old, new):
    p = Path(path)
    b = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in b else "\n"
    s = b.replace("\r\n", "\n")
    assert s.count(old) == 1, path
    p.write_bytes(s.replace(old, new).replace("\n", nl).encode("utf-8"))


edit("packaging/web_licenses.cmake",
     "double-precision FFT of the engine and the gateway for the lengths that PFFFT does not transform.",
     "double-precision FFT of the engine and the gateway for the lengths PFFFT does not transform.")
edit("android/build_apk.sh",
     """# libz.so, which the APK does not carry (WITH_ZLIB, framework_plan.md, Section 159.44).
cmake -DSRC="$root" -DDEST="$work/assets/web/licenses" -DWITH_PFFFT=ON -DWITH_HDF5=ON -DWITH_ZLIB=OFF \\
    -P "$root/packaging/web_licenses.cmake\"""",
     """# libz.so, which the APK does not carry (WITH_ZLIB, framework_plan.md, Section 159.44). FOR_ANDROID writes README.txt
# for the app: its parts, its runtime and the licence that applies without FFTW (Section 159.47).
cmake -DSRC="$root" -DDEST="$work/assets/web/licenses" -DWITH_PFFFT=ON -DWITH_HDF5=ON -DWITH_ZLIB=OFF -DFOR_ANDROID=ON \\
    -P "$root/packaging/web_licenses.cmake\"""")
print("ok")
