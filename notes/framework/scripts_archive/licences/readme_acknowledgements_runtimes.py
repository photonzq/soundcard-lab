"""The licences folder's README.txt as the user asked: the sentence on the program's own licence permitting the
combinations removed; the paragraph "These need no notice and are named for the record" made a plain acknowledgement
(SHA-1 and the matplotlib colour maps in the public domain; MD5 under its zlib-style licence, which is not public
domain); the runtimes paragraph with the Android app's runtime added and without "Neither asks for a notice in the
package". packaging/web_licenses.cmake, which writes the pages' copy of the README for each build, follows: its
ASIO-only variant of the GPL paragraph without the same sentence, and its Android runtimes paragraph without the
sentence on notices. Keeps each file's line ends; refuses when a passage is not found exactly once.
Argument: the repository root.
"""
import os
import sys

README_EDITS = [
    ("General Public License, version 3 (GPL-3.0.txt), which FFTW's \"version 2 or later\" allows. The program's own code keeps\n"
     "its licence (soundcardlab-LICENSE.txt), which permits these combinations.\n",
     "General Public License, version 3 (GPL-3.0.txt), which FFTW's \"version 2 or later\" allows.\n"),
    ("These need no notice and are named for the record: CivetWeb compiles in L. Peter Deutsch's MD5 (zlib-style licence,\n"
     "Aladdin Enterprises) and Steve Reid's SHA-1 (public domain) for the WebSocket handshake; the spectrogram's colour maps\n"
     "viridis, magma, inferno and plasma (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez,\n"
     "C. R. Anderton, R. S. Renslow) are copied from matplotlib, and their authors released them under CC0.\n",
     "CivetWeb compiles in Steve Reid's SHA-1, which is in the public domain, and L. Peter Deutsch's MD5 (zlib-style licence,\n"
     "Aladdin Enterprises), both for the WebSocket handshake. The spectrogram's colour maps viridis, magma, inferno and\n"
     "plasma (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez, C. R. Anderton, R. S. Renslow) are copied\n"
     "from matplotlib; their authors placed them in the public domain (CC0).\n"),
    ("The Windows programs are linked with Microsoft's static C and C++ runtime; the Linux programs with GCC's static C++\n"
     "runtime under the GCC Runtime Library Exception. Neither asks for a notice in the package.",
     "The Windows programs are linked with Microsoft's static C and C++ runtime; the Linux programs with GCC's static C++\n"
     "runtime under the GCC Runtime Library Exception; the Android app's libraries with LLVM's libc++ (the NDK's\n"
     "c++_static), statically, under the Apache License 2.0 with LLVM Exceptions. On Android the C library and the other\n"
     "system libraries the app uses (AAudio, zlib and the like) are the phone's own and do not come with the app."),
]

CMAKE_EDITS = [
    ("make the corresponding source code available, as the GPL describes. The program's own code keeps its licence\\n"
     "(soundcardlab-LICENSE.txt), which permits this combination.\")",
     "make the corresponding source code available, as the GPL describes.\")"),
    ("set(block \"The Android libraries are linked with LLVM's libc++, statically, under the Apache License 2.0 with LLVM\\n"
     "Exceptions, whose exception asks for no notice for the parts that a program's object code embeds.\")",
     "set(block \"The Android app's libraries are linked with LLVM's libc++ (the NDK's c++_static), statically, under the\\n"
     "Apache License 2.0 with LLVM Exceptions<scm-semicolon> the C library and the other system libraries they use (AAudio,"
     " zlib and the\\n"
     "like) are the phone's own and do not come with the app.\")"),
]


def edit(path, edits):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    body = text.replace("\r\n", "\n")
    for old, new in edits:
        if body.count(old) != 1:
            sys.exit(f"refused: a passage of {path} found {body.count(old)} times: {old[:70]}")
        body = body.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body.replace("\n", "\r\n") if crlf else body)
    print(f"edited {path}")


def main():
    root = sys.argv[1]
    edit(os.path.join(root, "licenses", "README.txt"), README_EDITS)
    edit(os.path.join(root, "packaging", "web_licenses.cmake"), CMAKE_EDITS)


if __name__ == "__main__":
    main()
