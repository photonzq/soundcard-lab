# The Steinberg ASIO SDK's host files (vendored)

These files come unchanged from Steinberg's ASIO SDK 2.3.5. The engine compiles `common/asio.cpp`,
`host/asiodrivers.cpp` and `host/pc/asiolist.cpp` into the library `asio_sdk` when it is configured with
`ENGINE_WITH_ASIO` (`engine/CMakeLists.txt`; `framework_plan.md`, Section 110). Without that option nothing here is
compiled.

## Where they come from

- The archive `ASIO-SDK_2.3.5_2026-12-10.zip`, to which Steinberg's link <https://www.steinberg.net/asiosdk> leads:
  <https://download.steinberg.net/sdk_downloads/ASIO-SDK_2.3.5_2026-12-10.zip>, 8 658 065 bytes, SHA-256
  `ef5c3d2d6ce0ee83adfd90dad9fc1c77a7e0e82e46218312ff610919503d8da6`, MD5 `d988357b2e03509411389d80cf4fa4a5` (the
  server's ETag), downloaded on 20 December 2026.
- From its folder `ASIOSDK/`, unchanged: `LICENSE.txt`, `README.md`, `changes.txt`, `common/asio.h`,
  `common/asio.cpp`, `common/asiosys.h`, `common/iasiodrv.h`, `host/asiodrivers.h`, `host/asiodrivers.cpp`,
  `host/ginclude.h`, `host/pc/asiolist.h`, `host/pc/asiolist.cpp`, and the logo
  `Steinberg ASIO Logo Artwork/ASIO-compatible-logo-Steinberg-TM-BW.png` that the SDK's README shows.
- The archive's text files end their lines with CR LF. The repository stores text with LF and gives a Windows checkout
  CR LF again (`.gitattributes`), so the files match the archive's byte for byte there.
- Not taken: the SDK's driver-side files (`common/combase.*`, `common/dllentry.cpp`, `common/register.cpp` and the
  others that build an ASIO driver), its sample host and sample driver, `host/asioconvertsamples.*`, its CMake files,
  the documentation PDFs (the SDK manual, the Usage Guidelines and the licensing agreement) and the other logo files.

## Licences

- `common/`: the ASIO interface. Its files refer to `LICENSE.txt`, under which the SDK may be used under the Steinberg
  ASIO License or under the GNU General Public License, version 3. The engine uses the GPLv3 option, so a build with
  `ENGINE_WITH_ASIO` is distributed under GPLv3 with its source (`framework_plan.md`, Sections 38.4 and 110.6).
- `host/`: the SDK's helpers. Each file carries its own licence: redistribution in source and binary form is permitted
  with the copyright notice, the conditions and the disclaimer retained, and Steinberg's name may not be used to endorse
  derived products without permission.
- The name ASIO and the logo are Steinberg's trademarks. Using them is optional under GPLv3; where the program uses
  them, Steinberg's Usage Guidelines (in the SDK archive, version 2.3.5) apply, and the sentence "ASIO is a registered
  trademark of Steinberg Media Technologies GmbH." goes into the credits and the documentation.

To update the SDK, replace these files with those of a newer archive, unchanged, and record the archive here.
