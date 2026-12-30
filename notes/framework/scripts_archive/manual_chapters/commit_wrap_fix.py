"""The commit that wrapped Chapter 5's paragraph on typing numbers at 120 characters, after the manual's check
(manual_check.py) found a line of 208 left by a hand edit in the REST sections' commit: HEAD's blob with this one
change, checked against the working file, committed through a temporary index; update-ref guarded by the old HEAD.
Run from the repository's root:

    python commit_wrap_fix.py"""
import os
import subprocess
import tempfile


def git(*a, data=None, env=None):
    r = subprocess.run(["git", *a], capture_output=True, input=data, env=env)
    assert r.returncode == 0, r.stderr.decode(errors="replace")
    return r.stdout


P = "notes/manual/ch05_main_page.md"
OLD = ('such as "2.2 u", is converted too. Other letters, the micro sign \u00b5, K and a unit after the prefix are not '
       "taken. The conversion is the page's own: a program sends plain numbers ([@sec:main-page-rest-routes]).")
NEW = ('such as "2.2 u", is converted too. Other letters, the micro sign \u00b5, K and a unit after the prefix are not '
       "taken. The\nconversion is the page's own: a program sends plain numbers ([@sec:main-page-rest-routes]).")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    text = git("show", f"{head}:{P}").decode("utf-8")
    crlf = "\r\n" in text
    t = text.replace("\r\n", "\n")
    assert t.count(OLD) == 1
    t = t.replace(OLD, NEW)
    data = (t.replace("\n", "\r\n") if crlf else t).encode("utf-8")
    with open(P, "rb") as f:
        assert f.read().replace(b"\r\n", b"\n") == data.replace(b"\r\n", b"\n"), "the working file holds other changes"
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        git("read-tree", head, env=env)
        blob = git("hash-object", "-w", "--stdin", "--no-filters", data=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{P}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    msg = b"Manual: Chapter 5's paragraph on typing numbers wrapped at 120 characters, as the manual's check asks\n"
    commit = git("commit-tree", tree, "-p", head, data=msg).decode().strip()
    git("update-ref", "-m", "manual line wrap", "refs/heads/main", commit, head)
    git("reset", "-q", "--", P)
    assert git("show", f"{commit}:{P}") == data
    print("committed", commit[:8])


if __name__ == "__main__":
    main()
