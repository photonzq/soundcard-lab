"""The snapshot reply's line clears 5 s after "Took <name>." (ui_audit.md, SHR-5; the user's choice); a refusal, a
"Nothing to take: ..." and "The gateway is not reachable." stay until the next snapshot, and a new snapshot cancels the
pending clear. Edits frontend/web/save.js and its check frontend/checks/save_snapshot_check.js (whose stand-in timer is
now kept and fired by the check), each by exact text replacement in the file's own line endings.
Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/snapshot_clears.py
"""
import sys

EDITS = {
    "frontend/web/save.js": [
        ('// "Took snap-20261210-162038." on the line; the list of its traces and the folder it was saved to, which the gateway\'s\n'
         '// answer goes on to give, are in the title. The line is not cleared after a time: whether it should be is the user\'s\n'
         '// call (SHR-5).\n',
         '// "Took snap-20261210-162038." on the line; the list of its traces and the folder it was saved to, which the gateway\'s\n'
         '// answer goes on to give, are in the title. That line clears after 5 s (the user\'s choice, SHR-5); a refusal and any\n'
         '// other answer stay until the next snapshot, which also cancels a clear still pending.\n'),
        ('    document.querySelectorAll("[data-snapshot]").forEach(b => b.addEventListener("click", async () => {\n'
         '        const out = document.querySelector("[data-snapshot-msg]");\n'
         '        b.disabled = true;\n'
         '        try {\n'
         '            const r = await fetch("/api/snapshot", {method: "POST"});\n'
         '            const m = await r.json();\n'
         '            say(out, shortText(m.message, m.level), String(m.message || ""), m.level === "error");\n'
         '        } catch (e) {\n',
         '    const CLEAR_MS = 5000;  // how long "Took <name>." stays on the line (SHR-5)\n'
         '    let clearTimer = 0;\n'
         '\n'
         '    document.querySelectorAll("[data-snapshot]").forEach(b => b.addEventListener("click", async () => {\n'
         '        const out = document.querySelector("[data-snapshot-msg]");\n'
         '        b.disabled = true;\n'
         '        clearTimeout(clearTimer);\n'
         '        try {\n'
         '            const r = await fetch("/api/snapshot", {method: "POST"});\n'
         '            const m = await r.json();\n'
         '            const text = shortText(m.message, m.level);\n'
         '            say(out, text, String(m.message || ""), m.level === "error");\n'
         '            if (m.level !== "error" && /^Took \\S+\\.$/.test(text))\n'
         '                clearTimer = setTimeout(() => say(out, "", "", false), CLEAR_MS);\n'
         '        } catch (e) {\n'),
    ],
    "frontend/checks/save_snapshot_check.js": [
        ('let answer = null, timers = 0;\n',
         'let answer = null, timers = [], cleared = 0;  // the timers save.js starts: [function, ms], kept to be fired here\n'),
        ('    setTimeout: () => { timers++; return timers; },\n',
         '    setTimeout: (fn, ms) => { timers.push([fn, ms]); return timers.length; },\n'
         '    clearTimeout: () => { cleared++; },\n'),
        ('    check("  no timer started: the line is not cleared after a time (timers)", timers, 0, 0);\n',
         '    check("  one timer started to clear the line (timers)", timers.length, 1, 0);\n'
         '    check("  after 5 s (ms)", timers.length ? timers[0][1] : NaN, 5000, 0);\n'
         '    timers[0][0]();\n'
         '    check("  when it fires, the line and its title are empty and keep their class (1 = yes)",\n'
         '          yes(line.textContent === "" && line.title === "" && line.className === "small"), 1, 0);\n'
         '    timers = [];\n'),
        ('    answer = {message: "Nothing to take: no trace has arrived yet.", level: "error"};\n'
         '    await button.fire("click");\n',
         '    const clearedBefore = cleared;\n'
         '    answer = {message: "Nothing to take: no trace has arrived yet.", level: "error"};\n'
         '    timers = [];\n'
         '    await button.fire("click");\n'
         '    check("a refusal: no timer, it stays until the next snapshot (timers)", timers.length, 0, 0);\n'
         '    check("  a new snapshot cancels a clear still pending (clearTimeout calls)", cleared - clearedBefore, 1, 0);\n'),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        text = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in text else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if text.count(old) != 1:
                sys.exit(f"{path}: {text.count(old)} matches of {old[:70]!r}; nothing written")
            text = text.replace(old, new)
        texts[path] = text
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
