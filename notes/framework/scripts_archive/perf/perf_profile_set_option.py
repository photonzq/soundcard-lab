"""Gives frontend/tools/perf_profile.py the option --set PAGE:ID=VALUE (repeatable): after a page is loaded, before its
warm-up, the profiler sets that control of the page and fires its change event, as a user's choice does; for example
--set main:persist=records:32 --set main:persist-count=sample --set main:persist-colour=map measures the scope's
persistence (colour grading). The settings applied are kept in the results. Exact text replacements.
Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_profile_set_option.py
"""
import sys

PATH = "frontend/tools/perf_profile.py"
EDITS = [
    ('all pages are opened at once, each in a window of its own, and the processes are measured over one window. The\n'
     'results go to --json and a table to the console. Nothing is played: --local opens no output stream unless --with-output.\n',
     'all pages are opened at once, each in a window of its own, and the processes are measured over one window. The\n'
     'results go to --json and a table to the console. Nothing is played: --local opens no output stream unless --with-output.\n'
     '\n'
     '--set PAGE:ID=VALUE (repeatable) sets a control of a page after it loads and fires its change event, as a user\'s choice\n'
     'does, before the warm-up: --set main:persist=records:32 --set main:persist-count=sample --set main:persist-colour=map\n'
     'measures the scope\'s persistence (colour grading), for example.\n'),
    ('            await cdp.call("Page.navigate", url=base + path)\n'
     '            await asyncio.sleep(args.warmup)\n',
     '            await cdp.call("Page.navigate", url=base + path)\n'
     '            if args.settings.get(path):\n'
     '                await asyncio.sleep(1.5)  # the page connected and took its first state\n'
     '                for ident, value in args.settings[path]:\n'
     '                    done = await cdp.js(SET_CONTROL % (json.dumps(ident), json.dumps(value)))\n'
     '                    print(f"  {path}: set {ident} = {value}: {done}")\n'
     '            await asyncio.sleep(args.warmup)\n'),
    ('def browser_procs(profile):\n',
     '# A control of the page set to a value, with its change event, as a user\'s choice: "ok", or why not.\n'
     'SET_CONTROL = """(() => { const e = document.getElementById(%s); if (!e) return "no such control";\n'
     '  e.value = %s; e.dispatchEvent(new Event("change", {bubbles: true})); return "ok"; })()"""\n'
     '\n'
     '\n'
     'def browser_procs(profile):\n'),
    ('    ap.add_argument("--json", default=None, help="write the results here")\n',
     '    ap.add_argument("--set", action="append", default=[], metavar="PAGE:ID=VALUE",\n'
     '                    help="set a control of a page after it loads (repeatable), e.g. main:persist=records:32")\n'
     '    ap.add_argument("--json", default=None, help="write the results here")\n'),
    ('    if args.pages is None:\n',
     '    args.settings = {}\n'
     '    for s in args.set:\n'
     '        page, _, rest = s.partition(":")\n'
     '        ident, eq, value = rest.partition("=")\n'
     '        if not eq or not ident:\n'
     '            ap.error(f"--set {s!r}: give PAGE:ID=VALUE")\n'
     '        path = "/" if page.strip("/") in ("", "main", "index") else "/" + page.strip("/")\n'
     '        args.settings.setdefault(path, []).append((ident, value))\n'
     '    if args.pages is None:\n'),
    ('        res.update(mode="local" if args.local else "remote", browser_program=Path(str(prc.EDGE)).name, gpu=args.gpu,\n',
     '        res.update(settings={p: [f"{i}={v}" for i, v in s] for p, s in args.settings.items()})\n'
     '        res.update(mode="local" if args.local else "remote", browser_program=Path(str(prc.EDGE)).name, gpu=args.gpu,\n'),
]


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in t else "\n"
    for old, new in EDITS:
        old, new = old.replace("\n", eol), new.replace("\n", eol)
        if t.count(old) != 1:
            sys.exit(f"{t.count(old)} matches of {old[:70]!r}; nothing written")
        t = t.replace(old, new)
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print(f"{PATH}: {len(EDITS)} edits")


if __name__ == "__main__":
    main()
