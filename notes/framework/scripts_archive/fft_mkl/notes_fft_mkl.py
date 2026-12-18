"""BUILDING.md: the section "oneMKL instead of FFTW" (building_mkl.md, beside this script) at the end of "A development
build", the rows of -Mkl and -MklDir in the build scripts' table, and oneMKL in the table of what an Ubuntu machine
needs; framework_plan.md: Section 94 (section94.md) after Section 93, at the end. Run from the repository's root."""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent


def text_of(name):
    t = (HERE / name).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    if "RESULTS" in t or "\nLINUX\n" in t:
        raise SystemExit(f"{name} still holds the placeholder")
    for n, line in enumerate(t.split("\n"), 1):
        if len(line) > 120:
            raise SystemExit(f"{name} line {n} is {len(line)} characters")
    return t


def edit(path, pairs, append=None):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old[:200]}")
        s = s.replace(old, new)
    if append:
        s = s.rstrip("\n") + "\n\n" + append + "\n"
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits" + (", appended" if append else ""))


building = text_of("building_mkl.md")
edit("BUILDING.md", [
    ("""| `-ZlibNg auto` | `--zlib-ng auto` |""",
     """| `-Mkl off` | `--mkl off` | oneMKL instead of FFTW for the double-precision transforms, dynamically linked (below, "oneMKL instead of FFTW"): `off` (the default) leaves it out; `on` links it and leaves FFTW out |
| `-MklDir DIR` | `--mkl-dir DIR` | oneMKL's folder for `-Mkl on` (default `mkl` in the dependency folder) |
| `-ZlibNg auto` | `--zlib-ng auto` |"""),
    ("""| Packages (optional) | `wget` or `curl`, `tar`, `coreutils` |""",
     """| oneMKL instead of FFTW (optional) | none from the distribution | conda's `mkl-devel` in `~/soundcard-deps/install/mkl`; `build.sh --mkl on` links it ("oneMKL instead of FFTW" below) |
| Packages (optional) | `wget` or `curl`, `tar`, `coreutils` |"""),
    ("""(`gateway/README.md`, "HDF5 exports").

## Starting a development build
""",
     """(`gateway/README.md`, "HDF5 exports").

""" + building + """

## Starting a development build
"""),
])
edit("notes/framework/framework_plan.md", [], append=text_of("section94.md"))
