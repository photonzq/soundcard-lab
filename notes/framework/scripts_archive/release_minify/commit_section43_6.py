"""Plan Section 43.6 (the pages' scripts minified by esbuild in the packages, on by default, as built) and BUILDING.md's
paragraph on it, committed through a private index from HEAD's text: section43_6.md inserted after Section 43.5,
before Section 44; Section 43's opening, Section 43.4's text and Table 84 told of the choice; BUILDING.md's paragraph
"The pages' scripts minified" inserted before "Unpacked anywhere"; this work's rows added to the README's rows of
release_minify/. Every committed blob checked, the shared index given the new blobs for these paths alone, and each
working file written with the committed text where it held HEAD's. No numbered item is added. The identity is the
repository's own.

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
BUILDING = "BUILDING.md"
SA = "notes/framework/scripts_archive/release_minify/"
SCRIPTS = [SA + n for n in ("section43_6.md", "minified_checks_trial.py", "page_load_trial.py",
                            "commit_minify_code.py", "commit_section43_6.py")]
STATE = pathlib.Path(".git") / "section43_6_head"
LAST_ROW = "| `release_minify/commit_section43_5.py` |"
ROWS = """| `release_minify/minified_checks_trial.py` | A one-off trial of esbuild's settings: every page check run on the repository and on a copy whose `frontend/web` holds the minified scripts; the checks that load whole scripts must pass on both. Not part of the build. Argument: the folder of the minified scripts. Needs Node.js. | Its printed lines, in Section 43.6 |
| `release_minify/page_load_trial.py` | A one-off load of every page in a headless Edge from the repository's `frontend/web` and from a package's `web/`, served as the render checks serve them; the package's pages must throw no uncaught exception that the repository's do not. Not part of the build. Argument: the package's web folder. | Its printed lines, in Section 43.6 |
| `release_minify/building_minify_paragraph.md` | BUILDING.md's paragraph "The pages' scripts minified" as inserted. | Historical |
| `release_minify/commit_minify_code.py` | The code of Section 43.6 (`packaging/minify_web.cmake`, the top `CMakeLists.txt`, the package scripts, `android/build_apk.sh`) committed through a private index, each changed file checked to replace no line but this work's. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
| `release_minify/section43_6.md` | The text of plan Section 43.6 as inserted. | Historical |
| `release_minify/commit_section43_6.py` | Section 43.6, the changes to Section 43's opening, 43.4 and Table 84, BUILDING.md's paragraph and these rows committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
BUILDING_PARA_FILE = HERE / "building_minify_paragraph.md"
MSG = ("Plan Section 43.6 and BUILDING.md: the pages' scripts minified by esbuild in the packages, on by default, as "
       "built in 611becdf: esbuild 0.28.2 pinned, downloaded once from the npm registry and checked against its "
       "SHA-512, one run over every web/*.js with --minify and no bundling (top-level names kept), the browsers the "
       "popovers need as the target. The checks test the repository's scripts before a package is made; a one-off "
       "trial ran every page check on the minified scripts, the 22 that load whole scripts passing on both. The 52 "
       "scripts take 1160.8 KiB in place of 2409.4 KiB, 405.3 KiB compressed in place of 736.8 KiB. Section 43's "
       "opening, 43.4 and Table 84 told of the choice; the scripts' rows in scripts_archive/README.md\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def once(text, a, b, what):
    if text.count(a) != 1:
        raise SystemExit(f"{what}: the text to change is not there once: {a[:70]!r}")
    return text.replace(a, b)


def edit_plan(text):
    if "\n### 43.6 " in text:
        raise SystemExit("the plan already has a Section 43.6")
    sub = (HERE / "section43_6.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    if "@PACKAGES@" in sub:
        raise SystemExit("section43_6.md still holds @PACKAGES@: put the packages' numbers in first")
    j = text.find("\n## 44. ")
    if j < 0 or "\n### 43.5 " not in text[:j]:
        raise SystemExit("Sections 43.5 and 44 are not where they were")
    text = text[:j].rstrip("\n") + "\n\n" + sub + "\n" + text[j + 1:]
    text = once(text, "core (item 4), and the debug files are an option (item 5); the scripts stay as they are, not "
                      "minified. The numbers come",
                "core (item 4), and the debug files are an option (item 5); the scripts, left as they were at first, "
                "are minified by esbuild in the packages since a later choice of the user's (Section 43.6). The "
                "numbers come", "Section 43's opening")
    text = once(text, "Table 84 lists the decisions with their cases and consequences. Four have been made:",
                "Table 84 lists the decisions with their cases and consequences. Five have been made:", "43.4")
    text = once(text, "5). The others stand as they are: the scripts not minified, the archives as they are, and no "
                      "link-time optimisation.",
                "5), and the scripts minified by esbuild in the packages, on by default (Section 43.6). The others "
                "stand as they are: the archives as they are, and no link-time optimisation.", "43.4")
    row = ("| | A full minifier with source maps | Up to 8 % less archive; a JavaScript toolchain in the release "
           "build; errors read through the maps |\n")
    text = once(text, row, row + "| | esbuild at the package's installation, on by default, downloaded and checked by "
                "the build (built; the user's choice, Section 43.6) | The scripts 1160.8 KiB in place of 2409.4 KiB, "
                "45 % less compressed; the repository's scripts and the checks unchanged; esbuild downloaded once per "
                "computer; no source maps |\n", "Table 84")
    return text


def edit_readme(text):
    if "release_minify/section43_6.md" in text:
        raise SystemExit("the README already has these rows")
    i = text.find(LAST_ROW)
    if i < 0:
        raise SystemExit("the README's release_minify rows are not where they were")
    j = text.index("\n", i) + 1
    return text[:j] + ROWS + text[j:]


def edit_building(text):
    para = BUILDING_PARA_FILE.read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n\n"
    if "**The pages' scripts minified.**" in text:
        raise SystemExit("BUILDING.md already has the paragraph")
    return once(text, "Unpacked anywhere, the zip runs", para + "Unpacked anywhere, the zip runs", "BUILDING.md")


EDITS = {PLAN: edit_plan, README: edit_readme, BUILDING: edit_building}


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    want[SA + "building_minify_paragraph.md"] = lf(BUILDING_PARA_FILE.read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n" + tree + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish():
    head, tree = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = wanted(head)
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    for path in EDITS:  # the working file takes the committed text where it held HEAD's
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == git("cat-file", "-p", f"{head}:{path}"):
            p.write_bytes(want[path].replace(b"\n", b"\r\n") if b"\r\n" in raw else want[path])
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == "finish":
        finish()
    else:
        raise SystemExit(__doc__)
