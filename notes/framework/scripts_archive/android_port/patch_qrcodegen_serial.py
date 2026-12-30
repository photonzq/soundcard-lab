"""Patches the vendored QR Code generator (android/third_party/qrcodegen, release v1.8.0) so that `javac -Xlint:all`
is quiet on it: DataTooLongException, an IllegalArgumentException and so Serializable through Throwable, declares no
serialVersionUID, which javac's serial lint reports. The patch adds the field with the value the JVM computes for the
unpatched class (`serialver io.nayuki.qrcodegen.DataTooLongException` on the class compiled from the release:
5688292565249210618L), so that the class's serialized form stays what it was. It writes the patched file, the patch
as a unified diff beside the sources (serialVersionUID.patch), and the change into the folder's README.md. Refuses if
the file is not the release's (its SHA-256) or the README lacks its anchor. Run from the repository's root.
"""
import difflib
import hashlib
import sys
from pathlib import Path

ROOT = Path("android/third_party/qrcodegen")
SRC = ROOT / "io/nayuki/qrcodegen/DataTooLongException.java"
PATCH = ROOT / "serialVersionUID.patch"
README = ROOT / "README.md"
RELEASE_SHA256 = "7661186dde4b27334fd94f4950f58522eaab256274388152e5cb8e35ef463e1a"

old = SRC.read_bytes()
if hashlib.sha256(old).hexdigest() != RELEASE_SHA256:
    sys.exit(f"{SRC} is not the release's file: nothing written")
text = old.decode("utf-8")
anchor = "public class DataTooLongException extends IllegalArgumentException {\n\t\n"
if text.count(anchor) != 1:
    sys.exit("the class declaration was not found once: nothing written")
new_text = text.replace(anchor, anchor + "\tprivate static final long serialVersionUID = 5688292565249210618L;"
                        "  // patched in: android/third_party/qrcodegen/README.md\n\t\n")
diff = "".join(difflib.unified_diff(text.splitlines(keepends=True), new_text.splitlines(keepends=True),
                                    fromfile="a/java/src/main/java/io/nayuki/qrcodegen/DataTooLongException.java",
                                    tofile="b/java/src/main/java/io/nayuki/qrcodegen/DataTooLongException.java"))

readme = README.read_text(encoding="utf-8")
r_anchor = "The library's later commits before this was taken"
if readme.count(r_anchor) != 1:
    sys.exit("README.md lacks its anchor: nothing written")
new_sha = hashlib.sha256(new_text.encode("utf-8")).hexdigest()
note = (
    "One change to the release, `serialVersionUID.patch`: `DataTooLongException.java` declares `serialVersionUID`, so\n"
    "that `javac -Xlint:all` gives no warning on the library ([serial]: the class is Serializable through `Throwable`).\n"
    "The value, 5688292565249210618L, is what `serialver` computes for the unpatched class, so its serialized form is\n"
    "unchanged; the app never serializes it. The patched file's SHA-256 is " + new_sha[:8] + "...; the other three\n"
    "files are the release's.\n\n")
readme = readme.replace(r_anchor, note + r_anchor)
readme = readme.replace("- Taken from `java/src/main/java/io/nayuki/qrcodegen/`, byte for byte:",
                        "- Taken from `java/src/main/java/io/nayuki/qrcodegen/`, byte for byte as released:")

# the README's opening and wrapping brought in line with the patch
for old_line, new_line in [("(notes/framework/android_main_screen.md). This folder holds four of the library's Java sources, unchanged.", "(notes/framework/android_main_screen.md). This folder holds four of the library's Java sources, one with the\nsmall change described below."), ('- Taken from `java/src/main/java/io/nayuki/qrcodegen/`, byte for byte as released: `QrCode.java` (SHA-256 ab2d9f05...),\n  `QrSegment.java` (70f10e51...), `BitBuffer.java` (d5496452...) and `DataTooLongException.java` (7661186d...).', '- Taken from `java/src/main/java/io/nayuki/qrcodegen/`, byte for byte as released: `QrCode.java` (SHA-256\n  ab2d9f05...), `QrSegment.java` (70f10e51...), `BitBuffer.java` (d5496452...) and `DataTooLongException.java`\n  (7661186d...).'), ("unchanged; the app never serializes it. The patched file's SHA-256 is 5a6d4d9b...; the other three\nfiles are the release's.", "unchanged; the app never serializes it. The patched file's SHA-256 is 5a6d4d9b...; the other three files are the\nrelease's.")]:
    if readme.count(old_line) == 1:
        readme = readme.replace(old_line, new_line)

SRC.write_bytes(new_text.encode("utf-8"))
PATCH.write_text(diff, encoding="utf-8", newline="\n")
README.write_text(readme, encoding="utf-8", newline="\n")
print("patched; new SHA-256", new_sha)
print(diff)
