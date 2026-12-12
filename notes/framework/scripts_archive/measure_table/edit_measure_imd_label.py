"""The intermodulation method's row is "IMD method" (the 13-character label column broke "Intermodulation" inside the
word); app.js and the checks of page_logic_check.js. Run from the repository's root."""
from pathlib import Path
def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new, count in pairs:
        assert s.count(old) == count, (path, old[:60], s.count(old)); s = s.replace(old, new)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)
patch("frontend/web/app.js", [('    return row("Intermodulation", sp, x => {', '    return row("IMD method", sp, x => {', 1)])
patch("frontend/checks/page_logic_check.js", [
    ('/<td class="mt-label">Intermodulation<\\/td>', '/<td class="mt-label">IMD method<\\/td>', 2),
    ('!elements["m-spec"].innerHTML.includes("Intermodulation")', '!elements["m-spec"].innerHTML.includes("IMD method")', 1)])
