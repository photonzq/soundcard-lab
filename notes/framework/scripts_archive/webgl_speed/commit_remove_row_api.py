"""The WebGL spectrogram's row() and rows() removed (the user's request): once the full rebuild wrote through rowTarget
(544e98bc), nothing called them. sgramgl.js loses both and alloc's comment states the kept store's old slots;
interfaces.md's passage on the picture says what reduces and uploads every kept row again since 544e98bc; plan
Section 156.17's item E says both were removed; the archive's README gains this script's row.

Each file is made from HEAD's blob with this change's hunks applied, each hunk found exactly once, so that another
session's uncommitted edit in the same file is never committed; the result is committed through a temporary index on
top of main, main moved with the old HEAD as guard. Afterwards the README is written back to the working tree only if
the working file still equals HEAD's blob as it was before the commit; the other three were edited in the working tree
and are compared with the commit's blobs and reported.

    python commit_remove_row_api.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/webgl_speed"
ME = f"{HERE}/commit_remove_row_api.py"
README = "notes/framework/scripts_archive/README.md"

HUNKS = {
    "frontend/web/sgramgl.js": [
        ("            // The ring of levels made F by cap (emptied), at a new size; then rows go in with row().\n"
         "            alloc(F, cap) {\n",
         "            // The ring of levels made F by cap, emptied, at a new size;"
         " at the same size the store keeps what it holds,\n"
         "            // its slots past the rows in use read by nothing (the shader stops at count),"
         " so that anything that comes\n"
         "            // to read the whole ring must empty it here. Rows go in through rowTarget().\n"
         "            alloc(F, cap) {\n"),
        ("            // One row of F levels (Float32Array) for its slot of the ring, uploaded at the next draw.\n"
         "            row(slot, data) {\n"
         "                if (lost || slot >= texCap) return;\n"
         "                mirror.set(data, slot * texF);\n"
         "                if (!dirty[slot]) {\n"
         "                    dirty[slot] = 1;\n"
         "                    dirtyList.push(slot);\n"
         "                }\n"
         "            },\n"
         "            // Every row at once: cap rows of F levels (Float32Array of F cap), uploaded now.\n"
         "            rows(data) {\n"
         "                if (lost) return;\n"
         "                mirror.set(data);\n"
         "                for (const s of dirtyList) dirty[s] = 0;\n"
         "                dirtyList = [];\n"
         "                gl.bindTexture(gl.TEXTURE_2D, levels);\n"
         "                gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, texF, texCap, gl.RED, gl.FLOAT, mirror);\n"
         "            },\n",
         ""),
    ],
    "notes/framework/interfaces.md": [
        ("  map therefore changes only uniforms and the 256 colours; a change of the frequency axis, the plot's size or"
         " the rows\n"
         "  reduces and uploads every kept row again.\n",
         "  map therefore changes only uniforms and the 256 colours; a change of the frequency axis or of the plot's"
         " extent along\n"
         "  it, a reset of the rows, or rows that came while the levels were out of date reduces and uploads every kept"
         " row again,\n"
         "  each straight into its slot (`rowTarget`); a change of the time axis alone keeps them"
         " (`webgl_drawing_review.md`,\n"
         "  optimisation 2).\n"),
    ],
    "notes/framework/framework_plan.md": [
        ("- **E. One copy less a row.** `rowTarget(slot)` gives the page the row's place in the texture's store, and"
         " `sgReduce`\n"
         "  writes into it.\n",
         "- **E. One copy less a row.** `rowTarget(slot)` gives the page the row's place in the texture's store, and"
         " `sgReduce`\n"
         "  writes into it. Once the full rebuild wrote through it too (544e98bc, `webgl_drawing_review.md`'s"
         " optimisation 2),\n"
         "  nothing called the renderer's `row()` or `rows()`, and the user had both removed; `alloc`'s comment now"
         " says that a\n"
         "  store kept at the same size holds old levels past the rows in use, which the shader never reads.\n"),
    ],
}

ROW_AFTER = "| `webgl_speed/commit_section156_17.py` |"
ROW = ("| `webgl_speed/commit_remove_row_api.py` | The WebGL spectrogram's unused `row()` and `rows()` removed from"
       " `sgramgl.js`, with `interfaces.md`'s passage on what uploads every kept row again,"
       " plan Section 156.17's item E"
       " and this row, each made from HEAD's blob with the change's hunks and committed through a temporary index. |"
       " Historical |")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def apply(f, text):
    for old, new in HUNKS[f]:
        if text.count(old) != 1:
            sys.exit(f"{f}: a hunk found {text.count(old)} times, not once")
        text = text.replace(old, new)
    return text


def readme_edit(text):
    if "`webgl_speed/commit_remove_row_api.py`" in text:
        sys.exit("README: the row is there already")
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the 156.17 commit row not found once")
    lines.insert(at[0] + 1, ROW)
    return "\n".join(lines)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    before = {f: git("show", f"{head}:{f}") for f in list(HUNKS) + [README]}
    blobs = {f: apply(f, before[f].decode("utf-8")).encode("utf-8") for f in HUNKS}
    blobs[README] = readme_edit(before[README].decode("utf-8")).encode("utf-8")
    me = Path(ME).read_bytes().replace(b"\r\n", b"\n")
    if b"\0" in me:
        sys.exit(f"{ME}: NUL bytes, a stale read")
    blobs[ME] = me
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    for f in HUNKS:  # the working files, edited by hand, against the commit's blobs
        same = Path(f).read_bytes().replace(b"\r\n", b"\n") == blobs[f]
        print(f, "working file = commit's blob" if same else "working file differs from the commit's blob (another "
              "session's edit, or a stale read)")
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: row() and rows() removed", "refs/heads/main", c, head)
    p = Path(README)
    work = p.read_bytes()
    if work.replace(b"\r\n", b"\n") != before[README]:
        print(f"{README}: the working file differs from HEAD's blob before the commit (another session's edit?): left "
              "as it is; bring it to the new HEAD by hand")
    else:
        p.write_bytes(blobs[README].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[README])
    git("reset", "-q", "--", *blobs.keys())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
