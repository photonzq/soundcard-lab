"""The licences carried by the web pages, as the user chose (framework_plan.md, Section 166.8): the top CMakeLists.txt
writes the pages' licenses folder with packaging/web_licenses.cmake at configure time and installs it as web/licenses/;
the Settings dialog ends with a link to its index; the two package checks expect the folder's index, README and one
renamed text. Each edit is an exact text that must occur once; writes nothing unless every one is found; keeps each
file's line endings. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

EDITS = {
    "CMakeLists.txt": [
        ("""    install(FILES "${SCM_LICENSES}/ASIO-SDK-host-LICENSE.txt" "${SCM_LICENSES}/GPL-3.0.txt" DESTINATION licenses)
endif()
""", """    install(FILES "${SCM_LICENSES}/ASIO-SDK-host-LICENSE.txt" "${SCM_LICENSES}/GPL-3.0.txt" DESTINATION licenses)
endif()
# The same texts for the pages: copied unchanged into web/licenses/, ".md" named ".txt", with a minimal index.html that
# the Settings dialog links and the gateway serves at /static/licenses/ (packaging/web_licenses.cmake, written here at
# configure time; framework_plan.md, Section 166.8)
include(packaging/web_licenses.cmake)
set(SCM_WITH_HDF5 OFF)
if(GATEWAY_HDF5 AND GATEWAY_HDF5_STATIC)
    set(SCM_WITH_HDF5 ON)
endif()
set(SCM_WITH_FFTW OFF)
if(ENGINE_FFTW OR GATEWAY_FFTW)
    set(SCM_WITH_FFTW ON)
endif()
set(SCM_WITH_ZLIBNG OFF)
if(GATEWAY_ZLIBNG)
    set(SCM_WITH_ZLIBNG ON)
endif()
set(SCM_WITH_ASIO OFF)
if(ENGINE_WITH_ASIO)
    set(SCM_WITH_ASIO ON)
endif()
set(SCM_WITH_PFFFT OFF)
if(ENGINE_PFFFT OR GATEWAY_PFFFT)
    set(SCM_WITH_PFFFT ON)
endif()
scm_web_licences("${CMAKE_CURRENT_BINARY_DIR}/web_licenses" "${CMAKE_CURRENT_SOURCE_DIR}" ${SCM_WITH_HDF5}
                 ${SCM_WITH_FFTW} ${SCM_WITH_ZLIBNG} ${SCM_WITH_ASIO} ${SCM_WITH_PFFFT})
install(DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/web_licenses/" DESTINATION web/licenses)
"""),
    ],
    "frontend/web/settings.js": [
        ("""            '<p id="shutdown-msg" class="small msg-line"></p>' +
            '<div class="buttons dialog-buttons"><button id="hdr-settings-close" type="button">Close</button></div>' +
""", """            '<p id="shutdown-msg" class="small msg-line"></p>' +
            // the licences that the package carries, copied into the pages by its build (framework_plan.md, 166.8)
            '<p class="small"><a id="hdr-licences" href="/static/licenses/index.html" target="_blank" ' +
            'rel="noopener">Licences</a></p>' +
            '<div class="buttons dialog-buttons"><button id="hdr-settings-close" type="button">Close</button></div>' +
"""),
    ],
    "packaging/package_check_linux.py": [
        ("""                "licenses/zlib-ng-LICENSE.md", "licenses/turbo-colormap-LICENSE.txt"):
        check(f"{rel} is there", (root / rel).is_file())
""", """                "licenses/zlib-ng-LICENSE.md", "licenses/turbo-colormap-LICENSE.txt",
                # the same texts for the pages, ".md" named ".txt" (framework_plan.md, Section 166.8)
                "web/licenses/index.html", "web/licenses/README.txt", "web/licenses/CivetWeb-LICENSE.txt"):
        check(f"{rel} is there", (root / rel).is_file())
"""),
    ],
    "packaging/package_check_windows.py": [
        ("""                "licenses/ASIO-SDK-LICENSE.txt", "licenses/ASIO-SDK-host-LICENSE.txt", "licenses/GPL-3.0.txt",
                "web/asio-compatible-logo.png"):
""", """                "licenses/ASIO-SDK-LICENSE.txt", "licenses/ASIO-SDK-host-LICENSE.txt", "licenses/GPL-3.0.txt",
                "web/asio-compatible-logo.png",
                # the same texts for the pages, ".md" named ".txt" (framework_plan.md, Section 166.8)
                "web/licenses/index.html", "web/licenses/README.txt", "web/licenses/CivetWeb-LICENSE.txt",
                "web/licenses/ASIO-SDK-LICENSE.txt"):
"""),
    ],
}


def main():
    staged = {}
    for rel, edits in EDITS.items():
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        t = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = t.count(old)
            if n != 1:
                sys.exit(f"{rel}: a text to change occurs {n} times, nothing written:\n{old[:200]}")
            t = t.replace(old, new)
        staged[rel] = (path, t.replace("\n", nl))
    for rel, (path, text) in staged.items():
        path.write_bytes(text.encode("utf-8"))
        print(f"{rel}: edited")


if __name__ == "__main__":
    main()
