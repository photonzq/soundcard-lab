"""Plan Section 27: the alt text of the five filter figures set to their captions' numbers. Each named the next
figure (Figure 49's image read "Figure 50", and so on to Figure 53's), a leftover of an earlier renumbering that
plan_numbers_check.py found; the captions and the numbering itself were right. The edits are functions of the text:
they are applied to the working files right before the commit, and to main's versions for the commit, which goes
through a temporary index (main's tree with these paths alone replaced). Then main moves with its old value as a
guard, the real index of these paths is reset to it, and every committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/figure_alt_text/commit_alt_text.py
"""
import os
import re
import subprocess
import tempfile

FA = "notes/framework/scripts_archive/figure_alt_text/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
OWN = [FA + "plan_numbers_check.py", FA + "commit_alt_text.py"]

# (image, the figure its alt text named, the figure its caption names)
FIXES = [
    ("framework_filter_stream.png", 50, 49),
    ("framework_filter_ingest.png", 51, 50),
    ("framework_filter_reader.png", 52, 51),
    ("framework_filter_bode.png", 53, 52),
    ("framework_filter_precision.png", 54, 53),
]

ROWS = [
    "## The filter figures' alt text matched to their captions (`figure_alt_text/`, plan Section 27)",
    "",
    "| Script | Purpose | Output |",
    "|---|---|---|",
    "| `figure_alt_text/plan_numbers_check.py` | The plan's numbering at a commit: the headings from a given section "
    "on, each equation, table and figure number defined once with none missing among the last fifteen, and every image "
    "whose alt text names another figure than the caption below it. It found the images of Figures 49 to 53 in Section "
    "27 naming the next figure each. Arguments: the repository's root, the commit and the first section to list. | "
    "Check |",
    "| `figure_alt_text/commit_alt_text.py` | The five alt texts set to their captions' numbers and these rows, "
    "applied to the working files and committed through a temporary index from main's versions. Run from the "
    "repository's root. | Historical |",
]

MESSAGE = (
    "Plan Section 27: the alt text of Figures 49 to 53 set to their captions' numbers. Each image's alt text named the "
    "next figure, a leftover of an earlier renumbering; the captions and the numbering were right. Found by "
    "plan_numbers_check.py, which checks that each equation, table and figure number is defined once with none "
    "missing and that each image's alt text matches its caption; the check and this commit's script are archived "
    "in scripts_archive/figure_alt_text"
)


def edit_plan(text):
    for image, old, new in FIXES:
        pattern = re.compile(r"!\[Figure %d\]\(figures/%s\)(\r?\n\r?\n\*Figure %d\.)" % (old, re.escape(image), new))
        found = pattern.findall(text)
        assert len(found) == 1, f"{image}: {len(found)} matches"
        text = pattern.sub(lambda m: "![Figure %d](figures/%s)%s" % (new, image, m.group(1)), text)
    return text


def edit_readme(text):
    assert "(`figure_alt_text/`" not in text
    nl = "\r\n" if "\r\n" in text else "\n"
    return text.rstrip("\r\n") + nl + nl + nl.join(ROWS) + nl


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(data):
    return data.replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    shared = {PLAN: edit_plan, README: edit_readme}
    # the working files first, so that they hold the same edits as the commit (other sessions' lines kept)
    for path, edit in shared.items():
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        open(path, "wb").write(edit(raw.decode("utf-8")).encode("utf-8"))
    meant = {p: lf(open(p, "rb").read()) for p in OWN}
    for path, edit in shared.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="alt-text-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in shared:
        same = lf(open(path, "rb").read()) == meant[path]
        print(f"{path}: the working file equals the committed version: {same}")


if __name__ == "__main__":
    main()
