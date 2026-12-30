# QR Code generator (Java), as the Android app carries it

The app draws the QR code of the pages' address with Project Nayuki's QR Code generator library
(notes/framework/android_main_screen.md). This folder holds four of the library's Java sources, one with the
small change described below.

- Release: v1.8.0, the latest release when taken; tag commit 720f62bddb7226106071d4728c292cb1df519ceb.
- Archive: https://codeload.github.com/nayuki/QR-Code-generator/tar.gz/refs/tags/v1.8.0, SHA-256
  2ec0a4d33d6f521c942eeaf473d42d5fe139abcfa57d2beffe10c5cf7d34ae60.
- Taken from `java/src/main/java/io/nayuki/qrcodegen/`, byte for byte as released: `QrCode.java` (SHA-256
  ab2d9f05...), `QrSegment.java` (70f10e51...), `BitBuffer.java` (d5496452...) and `DataTooLongException.java`
  (7661186d...).
- Left out: `QrSegmentAdvanced.java` (kanji and optimal segmentation, which a URL does not need; the two kept files
  name it in documentation comments only), `package-info.java`, and `module-info.java`, which needs Java 9 where the
  app is compiled at Java 8 (android/build_apk.sh).
- Licence: the MIT licence, in each source file's header and in `LICENSE.txt`, which is the "License" section of the
  release's Readme, unchanged. The APK's pages carry it as `QR-Code-generator-LICENSE.txt`
  (packaging/web_licenses.cmake).

One change to the release, `serialVersionUID.patch`: `DataTooLongException.java` declares `serialVersionUID`, so
that `javac -Xlint:all` gives no warning on the library ([serial]: the class is Serializable through `Throwable`).
The value, 5688292565249210618L, is what `serialver` computes for the unpatched class, so its serialized form is
unchanged; the app never serializes it. The patched file's SHA-256 is 5a6d4d9b...; the other three files are the
release's.

The library's later commits before this was taken change its Java code twice: a word in its documentation comments,
and a simpler computation of the alignment patterns' spacing that gives the same result; the release was kept.
