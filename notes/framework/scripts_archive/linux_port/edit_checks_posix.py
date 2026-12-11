"""frontend/checks on Linux as well as Windows (framework plan, Section 37.5): every check finds the engine, its tools,
the gateway, the recorder's status folder and the headless browser through scm_client/programs.py instead of
Windows' names and folders; input_processing_check.py, which checks Windows' processing of the input, says so and ends
on Linux; layout_dump builds on both systems. Prints what it changed in each file. Argument: the repository root."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
checks = root / "frontend" / "checks"
report = {}


def note(name, what):
    report.setdefault(name, []).append(what)


ENGINE_BIN = re.compile(
    r"def engine_bin\(\):\n(?:(?:    [^\n]*)?\n)*?    raise FileNotFoundError\([^\n]*engine\.exe[^\n]*\)\n")
ENGINES_RUNNING = re.compile(
    r"def engines_running\(\):\n    out = subprocess\.run\(\[\"tasklist\"[^\n]*\n[^\n]*\n    return out\.count\(\"engine\.exe\"\)\n")
ENGINE_RUNNING = re.compile(
    r"def engine_running\(\):\n    out = subprocess\.run\(\[\"tasklist\"[^\n]*\n    return \"engine\.exe\" in out\n")
EDGE_DEF = re.compile(
    r"EDGE = Path\(os\.environ\.get\(\"PROGRAMFILES\(X86\)\", r\"C:\\Program Files \(x86\)\"\)\) / \"Microsoft\" / "
    r"\"Edge\" / \"Application\" / \\\n    \"msedge\.exe\"\n")
IMPORT = "from scm_client import programs  # noqa: E402\n"

for path in sorted(checks.glob("*.py")):
    name = path.name
    s = path.read_text(encoding="utf-8")
    t = s
    t, n = ENGINE_BIN.subn("def engine_bin():\n    return programs.engine_dir()\n", t)
    if n:
        note(name, f"engine_bin through programs.engine_dir ({n})")
    t, n = ENGINES_RUNNING.subn("def engines_running():\n    return programs.engines_running()\n", t)
    if n:
        note(name, "engines_running through programs")
    t, n = ENGINE_RUNNING.subn("def engine_running():\n    return programs.engines_running() > 0\n", t)
    if n:
        note(name, "engine_running through programs")
    for q in ('"', "'"):
        k = t.count(f"/ {q}engine.exe{q}")
        if k:
            t = t.replace(f"/ {q}engine.exe{q}", "/ programs.ENGINE")
            note(name, f"engine program's name ({k})")
    t, n = EDGE_DEF.subn("EDGE = programs.browser()  # Edge on Windows, Chrome or Chromium on Linux\n", t)
    if n:
        note(name, "EDGE through programs.browser")
    old = '(p.info["name"] or "").lower() == "msedge.exe"'
    if old in t:
        t = t.replace(old, '(p.info["name"] or "").lower() in programs.BROWSER_PROCESSES')
        note(name, "the browser's process names")
    old = 'reg = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-recorder"'
    if old in t:
        t = t.replace(old, "reg = programs.recorder_registry()")
        note(name, "the recorder's status folder")
    for a, b in (("the folder of engine.exe", "the folder of the engine program"),
                 ("folder of engine.exe", "folder of the engine program")):
        if a in t:
            t = t.replace(a, b)
            note(name, "docstring")
    if t != s and "programs." in t and IMPORT not in t:
        m = re.search(r"^from scm_client[^\n]*\n", t, re.M)
        if m is not None:
            t = t[:m.start()] + IMPORT + t[m.start():]
        else:
            # A check that imports page_render_check, which puts frontend/ on the path: import after it.
            m = re.search(r"^(?:import page_render_check[^\n]*|from page_render_check import[^\n]*)\n", t, re.M)
            if m is None:
                raise SystemExit(f"{name}: no place for the import")
            t = t[:m.end()] + IMPORT + t[m.end():]
        note(name, "import")
    if t != s:
        path.write_text(t, encoding="utf-8", newline="\n")

# layout_check.py: layout_dump beside the engine program.
p = checks / "layout_check.py"
s = p.read_text(encoding="utf-8")
old = s[s.index("def find_dump():"):s.index("def main():")]
new = ('def find_dump():\n    if len(sys.argv) > 1:\n        return Path(sys.argv[1])\n'
       '    return programs.engine_tool("layout_dump")\n\n\n')
s = s.replace(old, new)
s = s.replace("    python frontend/checks/layout_check.py [path to layout_dump.exe]",
              "    python frontend/checks/layout_check.py [path to layout_dump]")
s = s.replace("from scm_client import layout as L  # noqa: E402\n", IMPORT + "from scm_client import layout as L  # noqa: E402\n")
p.write_text(s, encoding="utf-8", newline="\n")
note("layout_check.py", "find_dump through programs.engine_tool")

# input_processing_check.py: Windows' processing of the input only.
p = checks / "input_processing_check.py"
s = p.read_text(encoding="utf-8")
old = "    args = ap.parse_args()\n    bindir = engine_bin()\n"
assert s.count(old) == 1
s = s.replace(old, "    args = ap.parse_args()\n"
                   "    if os.name != \"nt\":\n"
                   "        print(\"Windows' processing of the input: Linux applies none (interfaces.md, Section 27.4); nothing \"\n"
                   "              \"to check\")\n"
                   "        return 0\n"
                   "    bindir = engine_bin()\n")
p.write_text(s, encoding="utf-8", newline="\n")
note("input_processing_check.py", "ends on Linux")

# gateway_cmd.py: the gateway's program and preset builds on both systems.
p = checks / "gateway_cmd.py"
s = p.read_text(encoding="utf-8")
s = s.replace(
    '"""The command line that starts the gateway for the live checks: the compiled gateway (gateway/, framework_plan.md\n'
    'Section 36), gateway.exe from SCM_GATEWAY_BIN when it names the program or its folder, else from the gateway\'s preset\n'
    'builds in %LOCALAPPDATA%\\\\soundcard-gateway-build (msvc-release, then msvc-debug), as the checks find the engine in\n'
    'soundcard-engine-build:\n',
    '"""The command line that starts the gateway for the live checks: the compiled gateway (gateway/, framework_plan.md\n'
    'Section 36), the gateway program (gateway.exe on Windows, gateway on Linux) from SCM_GATEWAY_BIN when it names the\n'
    'program or its folder, else from the gateway\'s preset builds in %LOCALAPPDATA%\\\\soundcard-gateway-build on Windows\n'
    '(msvc-release, then msvc-debug) or ~/soundcard-gateway-build on Linux (linux-release, then linux-debug), as the\n'
    'checks find the engine in soundcard-engine-build:\n')
s = s.replace("import os\nfrom pathlib import Path\n",
              "import os\nimport sys\nfrom pathlib import Path\n\n"
              "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n"
              "from scm_client import programs  # noqa: E402\n")
old = s[s.index("def gateway_exe():"):s.index("def gateway_command():")]
new = ('def gateway_exe():\n'
       '    """The gateway program the checks start; FileNotFoundError when there is none."""\n'
       '    env = os.environ.get("SCM_GATEWAY_BIN", "")\n'
       '    if env:\n'
       '        p = Path(env)\n'
       '        p = p / programs.GATEWAY if p.is_dir() else p\n'
       '        if p.is_file():\n'
       '            return p\n'
       '        raise FileNotFoundError(f"SCM_GATEWAY_BIN names {env}, where there is no {programs.GATEWAY}")\n'
       '    for preset in programs.PRESETS[:2]:\n'
       '        p = programs.build_root("gateway") / preset / programs.GATEWAY\n'
       '        if p.is_file():\n'
       '            return p\n'
       '    raise FileNotFoundError(f"{programs.GATEWAY} not found: build the gateway with its presets (README.md) or set "\n'
       '                            "SCM_GATEWAY_BIN")\n\n\n')
s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
note("gateway_cmd.py", "gateway program and presets through programs")

# layout_dump on both systems.
p = root / "notes" / "framework" / "scripts_archive" / "engine_diagnostics" / "CMakeLists.txt"
s = p.read_text(encoding="utf-8")
s = s.replace("add_engine_diagnostic(platform_checks engine_platform)\n",
              "add_engine_diagnostic(platform_checks engine_platform)\nadd_engine_diagnostic(layout_dump engine_platform)\n")
s = s.replace("pass_checks filter_feed_tool\n                  platform_checks)",
              "pass_checks filter_feed_tool\n                  platform_checks layout_dump)")
s = s.replace("    add_engine_diagnostic(layout_dump engine_win)\n", "")
s = s.replace("add_dependencies(diagnostics device_lister fft_demo layout_dump loopback_probe sysfx_tool)",
              "add_dependencies(diagnostics device_lister fft_demo loopback_probe sysfx_tool)")
p.write_text(s, encoding="utf-8", newline="\n")
note("engine_diagnostics/CMakeLists.txt", "layout_dump on both systems")

for k in sorted(report):
    print(f"{k}: {'; '.join(report[k])}")
