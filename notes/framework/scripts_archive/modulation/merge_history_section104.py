"""The merge of main's plan Section 104 (commit 8f085bf3: the preview's scope history keeps a slack of a quarter of its
length and moves its frames only when the slack is full) into the branch gen-modulation, whose own history (a buffer of
twice the length) it replaces, as agreed with the session that wrote Section 104:

- in gateway/src/processing.h and processing.cpp, each conflict takes main's side (the struct with `room`,
  history_init and history_add as main has them);
- history_reserve, the branch's own, grows the history on main's layout: room = frames + max(frames / 4, 1), the newest
  n frames copied to the start of the new buffer, w = n; its declaration's comment says so;
- monitor_close (gateway/src/preview.cpp) empties the history whole: n, w, cap and room to 0;
- preview_check's check_history tests main's buffer: w within room.

Run in the branch's clone during the merge (`git merge --no-commit origin/main` left the two files in conflict):
    python merge_history_section104.py <repository root>
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
CONFLICT = re.compile(r"<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> origin/main\n", re.S)


def take_theirs(text, name):
    n = len(CONFLICT.findall(text))
    if n == 0:
        raise SystemExit(f"{name}: no conflict to resolve")
    return CONFLICT.sub(lambda m: m.group(2), text), n


def once(text, old, new, name):
    if text.count(old) != 1:
        raise SystemExit(f"{name}: expected one occurrence of {old[:80]!r}, found {text.count(old)}")
    return text.replace(old, new)


def edit(rel, fn):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = fn(raw.replace("\r\n", "\n"))
    if "<<<<<<<" in text or ">>>>>>>" in text:
        raise SystemExit(f"{rel}: a conflict marker is left")
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("resolved", rel)


def header(text):
    text, n = take_theirs(text, "processing.h")
    return once(text,
                "// The history made to keep at least `frames` frames, with the newest it holds; it never shrinks (history_init does).\n",
                "// The history made to keep at least `frames` frames, with the newest n it holds, on the layout above: room =\n"
                "// frames + max(frames / 4, 1), the n frames copied to the buffer's start, w = n. It never shrinks (history_init\n"
                "// does). The Generator page's preview grows it for a span above a second (framework_plan.md, Section 105).\n",
                "processing.h")


def source(text):
    text, n = take_theirs(text, "processing.cpp")
    old = ("void history_reserve(ScopeHistory* h, uint64_t frames) {\n"
           "    if (frames <= h->cap) return;\n"
           "    const uint64_t ch = h->channels, keep = h->n;\n"
           "    std::vector<float> buf(static_cast<size_t>(2 * frames * ch), 0.0f);\n"
           "    if (keep > 0)\n"
           "        std::memcpy(buf.data(), h->buf.data() + (h->w - keep) * ch, static_cast<size_t>(keep * ch) * sizeof(float));\n"
           "    h->buf.swap(buf);\n"
           "    h->cap = frames;\n"
           "    h->w = keep;\n"
           "}\n")
    new = ("void history_reserve(ScopeHistory* h, uint64_t frames) {\n"
           "    if (frames <= h->cap) return;\n"
           "    const uint64_t ch = h->channels, keep = h->n;\n"
           "    const uint64_t room = frames + std::max<uint64_t>(frames / 4, 1);  // history_init's slack\n"
           "    std::vector<float> buf(static_cast<size_t>(room * ch), 0.0f);\n"
           "    if (keep > 0)\n"
           "        std::memcpy(buf.data(), h->buf.data() + (h->w - keep) * ch, static_cast<size_t>(keep * ch) * sizeof(float));\n"
           "    h->buf.swap(buf);\n"
           "    h->cap = frames;\n"
           "    h->room = room;\n"
           "    h->w = keep;\n"
           "}\n")
    return once(text, old, new, "processing.cpp")


def preview(text):
    return once(text,
                "    mon->scope.history.n = 0;\n    mon->scope.history.w = 0;\n    mon->scope.history.cap = 0;\n",
                "    mon->scope.history.n = 0;\n    mon->scope.history.w = 0;\n    mon->scope.history.cap = 0;\n"
                "    mon->scope.history.room = 0;\n",
                "preview.cpp")


def check(text):
    return once(text,
                "            bool ok = got == want && h.n == want && h.end_index == written && h.w <= 2 * h.cap && h.n <= h.w;\n",
                "            bool ok = got == want && h.n == want && h.end_index == written && h.w <= h.room && h.n <= h.w;\n",
                "preview_check.cpp")


def main():
    edit("gateway/src/processing.h", header)
    edit("gateway/src/processing.cpp", source)
    edit("gateway/src/preview.cpp", preview)
    edit("gateway/checks/preview_check.cpp", check)


if __name__ == "__main__":
    main()
