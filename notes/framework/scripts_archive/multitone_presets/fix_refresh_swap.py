"""refresh_package_windows.ps1's swap fixed, as the user asked ("Fix the script") after a swap on 30 December left the
runnable build missing (framework_plan.md, Section 38.13): Remove-Item on the old folder deleted its files and then
failed on the folder itself, which another process held open. The old folder is now renamed aside first, which fails
whole and leaves it as it was; the new folder then takes the name, and the old one is deleted last. The zip is copied
beside the builds and the export removed before the script looks for a running program, so that both happen when the
swap has to wait. Also: plan 38.13's paragraph on the swap (section38_13_swap.md beside this script), the script's index
row, and the rows of this script and of refresh_swap_check.ps1.

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result is
HEAD's text plus these hunks alone. A working file is written only when it holds HEAD's text (or the result already);
otherwise the hunks are applied to it as it stands if each anchor occurs there once, else it is left alone and said so.
With --commit and a message file, the files and the scripts are committed through a temporary index; main is moved
only if it is still the HEAD read, the shared index's entries are set to the new blobs, and the blobs are read back.

Usage, from anywhere:
    python fix_refresh_swap.py <repository root> [--check | --write | --commit <message file>] [--script-only]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PS1 = "notes/framework/scripts_archive/multitone_presets/refresh_package_windows.ps1"
PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/multitone_presets"
SCRIPTS = [f"{FOLDER}/fix_refresh_swap.py", f"{FOLDER}/refresh_swap_check.ps1", f"{FOLDER}/section38_13_swap.md"]

EDITS = {
    PS1: [
        (r'''# may be another build's, unpacked in place of the old folder when no program runs from it, and the zip and the build
# log kept beside it.
''',
         r'''# may be another build's, unpacked in place of the old folder when no program runs from it, and the zip and the build
# log kept beside it. The old folder is renamed aside before the new one takes its name and deleted last, so that no
# failure leaves the runnable build missing (framework_plan.md, Section 38.13).
'''),
        (r'''$running = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path $dest "soundcardlab\*") }
if ($running) { throw "a program runs from $dest\soundcardlab: the new zip stays at $($zip.FullName)" }
$target = Join-Path $dest "soundcardlab"
$unpack = Join-Path $dest "soundcardlab-unpack-$short"
if (Test-Path $unpack) { Remove-Item -Recurse -Force $unpack }
Expand-Archive -Path $zip.FullName -DestinationPath $unpack  # the zip's top folder is soundcardlab-<version>-windows-x64
$inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
if (Test-Path $target) { Remove-Item -Recurse -Force $target }
Move-Item $inner.FullName $target
Remove-Item -Recurse -Force $unpack
Copy-Item $zip.FullName $dest
Remove-Item -Recurse -Force $export
''',
         r'''Copy-Item $zip.FullName $dest       # the zip beside the builds, whether or not the swap below takes place
Remove-Item -Recurse -Force $export  # no longer needed, also when the swap below has to wait
$running = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path $dest "soundcardlab\*") }
if ($running) { throw "a program runs from $dest\soundcardlab: the new zip stays at $(Join-Path $dest $zip.Name)" }
$target = Join-Path $dest "soundcardlab"
$unpack = Join-Path $dest "soundcardlab-unpack-$short"
if (Test-Path $unpack) { Remove-Item -Recurse -Force $unpack }
Expand-Archive -Path $zip.FullName -DestinationPath $unpack  # the zip's top folder is soundcardlab-<version>-windows-x64
$inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
# The swap (framework_plan.md, Section 38.13). Remove-Item on a folder that another process holds open, such as an
# Explorer window or a shell whose current folder it is, deletes the files and then fails on the folder itself, which
# left the runnable build missing once. So the old folder is first renamed aside, which fails whole and leaves it as it
# was while anything holds it; the new one then takes its name; the old one is deleted last, where a failure only
# leaves it beside the new one. refresh_swap_check.ps1 runs these lines, from here to the end of the swap.
$aside = Join-Path $dest "soundcardlab-old-$short"
if (Test-Path $aside) { Remove-Item -Recurse -Force $aside }
if (Test-Path $target) {
    try { Rename-Item -LiteralPath $target -NewName (Split-Path $aside -Leaf) -ErrorAction Stop }
    catch { throw "$target is held open by another process and was left as it was; the new build is at $($inner.FullName)" }
}
Move-Item -LiteralPath $inner.FullName -Destination $target
Remove-Item -Recurse -Force $unpack
try { Remove-Item -Recurse -Force $aside -ErrorAction Stop } catch { "the old build stays at ${aside}: $($_.Exception.Message)" }
# the end of the swap
'''),
    ],
}


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def plan_and_index(root):
    """The hunks for the plan (38.13's paragraph, from section38_13_swap.md) and the index (rows)."""
    swap = (root / FOLDER / "section38_13_swap.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    long = [line for line in swap.split("\n") if len(line) > 120]
    if long:
        raise SystemExit(f"section38_13_swap.md: lines over 120 characters: {long}")
    plan = [("\n## 39. Radio reception below about 100 kHz, an idea for later\n",
             "\n" + swap + "\n\n## 39. Radio reception below about 100 kHz, an idea for later\n")]
    old_row = ("the zip of that name, not the shared folder's newest, unpacked in place of the old folder when no program "
               "runs from it. Arguments: `-Repo`, `-Commit`. | Current |")
    new_row = ("the zip of that name, not the shared folder's newest, copied beside the builds and unpacked in place of the "
               "old folder when no program runs from it, the old folder renamed aside first and deleted last (plan "
               "Section 38.13). Arguments: `-Repo`, `-Commit`. | Current |")
    rows = [
        "| `multitone_presets/refresh_swap_check.ps1` | Runs `refresh_package_windows.ps1`'s own swap lines (from "
        "`$aside = ` to the end of the swap, read from the script) on scratch folders: with nothing holding the old "
        "build, and with a process whose current folder is the old build, started by the check and stopped by its id. "
        "Arguments: none. | Printed |",
        "| `multitone_presets/fix_refresh_swap.py` | That swap rewritten (the old folder renamed aside first, deleted "
        "last; the zip copied and the export removed before the check for a running program), plan 38.13's paragraph "
        "(`section38_13_swap.md`), the script's row and these rows; with `--commit`, the commit through a temporary "
        "index. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |",
        "| `multitone_presets/section38_13_swap.md` | The paragraph of plan Section 38.13 on the swap, as "
        "`fix_refresh_swap.py` puts it into the plan. | Historical |",
    ]
    return plan, old_row, new_row, rows


def with_hunks(text, path, root):
    if path == PS1:
        edits = EDITS[PS1]
    elif path == PLAN:
        edits = plan_and_index(root)[0]
    else:
        _, old_row, new_row, rows = plan_and_index(root)
        if text.count(old_row) != 1 or "`multitone_presets/refresh_swap_check.ps1`" in text:
            return None
        lines = text.replace(old_row, new_row).split("\n")
        hits = [i for i, line in enumerate(lines) if line.startswith("| `multitone_presets/refresh_package_windows.ps1`")]
        if len(hits) != 1:
            return None
        lines[hits[0] + 1:hits[0] + 1] = rows
        return "\n".join(lines)
    for old, new in edits:
        if text.count(old) != 1:
            print(f"   {path}: anchor found {text.count(old)} times: {old[:80]!r}")
            return None
        text = text.replace(old, new)
    return text


def expected(root, paths):
    out, old = {}, {}
    for path in paths:
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path, root)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has an anchor not there once, or holds the hunks already")
        out[path] = new
    return out, old


def write_working(root, path, new, old):
    target = root / path
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    result = new if text == old else with_hunks(text, path, root)
    if result is None:
        return "LEFT ALONE: it holds other changes and an anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    new_texts, old_texts = expected(root, [PS1, PLAN, INDEX])
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    for path in SCRIPTS:
        contents[path] = (root / path).read_bytes().replace(b"\r\n", b"\n")
    blobs = {path: git(root, "hash-object", "-w", "--stdin", data=data).decode().strip()
             for path, data in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for path, blob in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    for path, data in contents.items():
        same = git(root, "show", f"{new}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    for path in new_texts:
        print(f"{path} (working file): {write_working(root, path, new_texts[path], old_texts[path])}")
    print(f"main {head[:8]} -> {new[:8]}")


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    paths = [PS1] if "--script-only" in sys.argv[2:] else [PS1, PLAN, INDEX]
    new_texts, old_texts = expected(root, paths)
    for path, text in new_texts.items():
        if "--write" in sys.argv[2:]:
            print(f"{path}: {write_working(root, path, text, old_texts[path])}")
        else:
            print(f"{path}: HEAD's text with the hunks, {text.count(chr(10)) - old_texts[path].count(chr(10))} lines"
                  " added")


if __name__ == "__main__":
    main()
