Licences of this package

soundcardlab-LICENSE.txt   the program itself (the engine, the gateway, the recorder, the launcher and the pages)

The program contains, or contains code derived from, these components, each under its own licence:

CivetWeb-LICENSE.md     CivetWeb (MIT licence): the gateway's HTTP and WebSocket server.
yyjson-LICENSE.txt      yyjson (MIT licence): JSON reading and writing in the gateway and the engine.
pocketfft-LICENSE.md    pocketfft (3-clause BSD licence): the FFT of the engine and the gateway.
SciPy-LICENSE.txt       SciPy (3-clause BSD licence): the gateway's filter designs, its bounded least-squares fit
                        (least_squares, method "trf") and other numerical routines are ports of SciPy's.
NumPy-LICENSE.txt       NumPy (3-clause BSD licence): numerical routines of the gateway are ports of NumPy's
                        (polynomial roots, interpolation and the like).
Selawik-LICENSE.txt     Selawik (SIL Open Font License 1.1): the pages' text font, the release's unmodified files.
scm-icons-LICENSE.txt   The pages' icon font (MIT licence, Microsoft Corporation).
HDF5-COPYING.txt        HDF5 (BSD-style licence, The HDF Group): the HDF5 exports, linked into the gateway and the
HDF5-COPYING_LBNL.txt   recorder; the second file covers the parts Lawrence Berkeley National Laboratory contributed.
zlib-LICENSE.txt        zlib (zlib licence): HDF5's deflate compression.

These need no notice and are named for the record: CivetWeb compiles in L. Peter Deutsch's MD5 (zlib-style licence,
Aladdin Enterprises) and Steve Reid's SHA-1 (public domain) for the WebSocket handshake; the spectrogram's colour maps
viridis, magma and inferno (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez, C. R. Anderton,
R. S. Renslow) are copied from matplotlib, and their authors released them under CC0.

The Windows programs are linked with Microsoft's static C and C++ runtime; the Linux programs with GCC's static C++
runtime under the GCC Runtime Library Exception. Neither asks for a notice in the package.
