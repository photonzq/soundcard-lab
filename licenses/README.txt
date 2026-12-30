Licences of this package

soundcardlab-LICENSE.txt   the program itself (the engine, the gateway, the recorder, the launcher and the pages)

The program contains, or contains code derived from, these components, each under its own licence:

CivetWeb-LICENSE.md     CivetWeb (MIT licence): the gateway's HTTP and WebSocket server.
yyjson-LICENSE.txt      yyjson (MIT licence): JSON reading and writing in the gateway and the engine.
pocketfft-LICENSE.md    pocketfft (3-clause BSD licence): the single-precision FFT of the engine.
FFTW-COPYING.txt        FFTW 3.3.10 (GNU General Public License, version 2 or later; Matteo Frigo and the
FFTW-COPYRIGHT.txt      Massachusetts Institute of Technology): the double-precision FFT of the engine and the gateway.
SciPy-LICENSE.txt       SciPy (3-clause BSD licence): the gateway's filter designs, its bounded least-squares fit
                        (least_squares, method "trf") and other numerical routines are ports of SciPy's.
NumPy-LICENSE.txt       NumPy (3-clause BSD licence): numerical routines of the gateway are ports of NumPy's
                        (polynomial roots, interpolation and the like).
Selawik-LICENSE.txt     Selawik (SIL Open Font License 1.1): the pages' text font, the release's unmodified files.
scm-icons-LICENSE.txt   The pages' icon font (MIT licence, Microsoft Corporation).
HDF5-COPYING.txt        HDF5 (BSD-style licence, The HDF Group): the HDF5 exports, linked into the gateway and the
HDF5-COPYING_LBNL.txt   recorder; the second file covers the parts Lawrence Berkeley National Laboratory contributed.
zlib-LICENSE.txt        zlib (zlib licence): HDF5's deflate compression.
zlib-ng-LICENSE.md      zlib-ng 2.2.4 (zlib licence): the deflate compression of the scope's persistence pictures.
turbo-colormap-LICENSE.txt
                        The colour map turbo (Apache License 2.0, Google LLC; Anton Mikhailov): one of the colour
                        maps of the spectrogram and of the persistence pictures.

In the Windows package only:

ASIO-SDK-LICENSE.txt    The Steinberg ASIO SDK 2.3.5 (Steinberg Media Technologies GmbH), its interface files: the
                        engine's ASIO drivers among the devices. The SDK may be used under the Steinberg ASIO License
                        or under the GNU General Public License, version 3; this program uses the GPLv3 option.
ASIO-SDK-host-LICENSE.txt
                        The ASIO SDK's host files (the driver list and the driver loading), under their own licence.
GPL-3.0.txt             The GNU General Public License, version 3.

The pages show Steinberg's ASIO Compatible logo, unaltered, beside the device lists when ASIO drivers are offered, as
Steinberg's usage guidelines for ASIO ask. ASIO is a registered trademark of Steinberg Media Technologies GmbH.

Because the engine and the gateway are linked with FFTW, which is under the GNU General Public License (version 2 or
later), the package as a whole is distributed under that licence: anyone who passes it on must do so under the GPL and
make the corresponding source code available, as the GPL describes (FFTW-COPYING.txt). The Windows package's engine is
also linked with the ASIO SDK under its GPLv3 option, so the Windows package as a whole is distributed under the GNU
General Public License, version 3 (GPL-3.0.txt), which FFTW's "version 2 or later" allows.

CivetWeb compiles in Steve Reid's SHA-1, which is in the public domain, for the WebSocket handshake. The spectrogram's
colour maps viridis, magma, inferno and plasma (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez,
C. R. Anderton, R. S. Renslow) are copied from matplotlib; their authors placed them in the public domain (CC0).

Built with clang (the Linux build with LLVM and the Android app), the engine and the gateway take the logarithm of
their dB levels from a function after fdlibm's e_log.c, under its notice: "Copyright (C) 1993 by Sun Microsystems,
Inc. All rights reserved. Developed at SunSoft, a Sun Microsystems, Inc. business. Permission to use, copy, modify,
and distribute this software is freely granted, provided that this notice is preserved."

The Windows programs are linked with Microsoft's static C and C++ runtime; the Linux programs with GCC's static C++
runtime under the GCC Runtime Library Exception. The Android app carries LLVM's C++ runtime as libc++_shared.so, under
the Apache License 2.0 with LLVM Exceptions, whose text comes with the app (LLVM-runtimes-LICENSE.txt). On Android the
C library and the other system libraries the app uses (AAudio, zlib and the like) are the phone's own and do not come
with the app.
