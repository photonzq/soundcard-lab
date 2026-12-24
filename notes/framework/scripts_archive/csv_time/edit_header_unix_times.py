r"""Every time a CSV's header states is given as ISO 8601 and as Unix seconds, in the header only, as the user asked
for the ease of a reader's code (interfaces.md, Section 37.1). The written time and a time series' time zero already
were; this adds the rest:

  - gateway/src/impedance.cpp: the sweep's CSV (/impedance/result.csv) says when it was measured as "measured: <ISO>"
    and "measured_unix: <Unix>" instead of ", measured <local time without offset>" in its title line, and the
    Thiele-Small CSV (/impedance/ts.csv) its runs' times as "free_air_measured" and "loaded_measured" with their
    "_unix" lines; the title and note keep the run numbers;
  - frontend/web/fra_decay.js: the decay views' CSV, which had no time, gets "* written: " and "* written_unix: " after
    its title line, in its REW-style comment mark;
  - frontend/checks/fra_decay_render_check.py: the check of those two lines, the ISO text read back as the Unix seconds;
  - gateway/checks/data/impedance_service.json: the reference CSVs with the measured lines, at the check's clock t0
    (-05:00), the times from Python's datetime and the file rewritten in exactly its own JSON form;
  - notes/framework/interfaces.md, Section 37: the rule in 37.1, the files in 37.2, the checks in 37.4.

Idempotent: an insertion checks for its new text first, a replacement for its old text first. Files keep their line
endings.

Usage: python edit_header_unix_times.py <repository root>"""
import datetime as dt
import json
import re
import sys
import textwrap
from pathlib import Path

root = Path(sys.argv[1])
OFFSET_MIN = -300  # the gateway checks' fixed UTC offset (csv_time_set_for_check)


def iso(t):
    ms = round(t * 1000)
    x = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(milliseconds=ms)
    return x.astimezone(dt.timezone(dt.timedelta(minutes=OFFSET_MIN))).isoformat(timespec="milliseconds")


def unix(t):
    ms = round(t * 1000)
    return f"{'-' if ms < 0 else ''}{abs(ms) // 1000}.{abs(ms) % 1000:03d}"


def wrap(par, width=120, first="", rest=""):
    """A paragraph wrapped at width, each $...$ and `...` kept on one line."""
    parts = re.split(r"(\$[^$]+\$|`[^`]+`)", par)
    prot = "".join(p.replace(" ", "\x00") if p[:1] in "$`" else p for p in parts)
    lines = textwrap.wrap(prot, width, initial_indent=first, subsequent_indent=rest, break_on_hyphens=False,
                          break_long_words=False)
    return "\n".join(line.replace("\x00", " ") for line in lines)


class Doc:
    def __init__(self, rel):
        self.path = root / rel
        raw = self.path.read_bytes().decode("utf-8")
        self.crlf = "\r\n" in raw
        self.text = raw.replace("\r\n", "\n")
        self.rel = rel

    def replace(self, old, new, what):
        if self.text.count(old) == 1:
            self.text = self.text.replace(old, new)
            print(f"{self.rel}: {what}")
        elif new in self.text:
            print(f"{self.rel}: {what}: made already")
        else:
            raise SystemExit(f"{self.rel}: {what}: the old text is there {self.text.count(old)} times")

    def insert_before(self, anchor, new, what):
        if new in self.text:
            print(f"{self.rel}: {what}: made already")
            return
        if self.text.count(anchor) != 1:
            raise SystemExit(f"{self.rel}: {what}: the anchor is there {self.text.count(anchor)} times")
        self.text = self.text.replace(anchor, new + anchor)
        print(f"{self.rel}: {what}")

    def save(self):
        self.path.write_bytes((self.text.replace("\n", "\r\n") if self.crlf else self.text).encode("utf-8"))


# ---- gateway/src/impedance.cpp ---------------------------------------------------------------------------------------
cpp = Doc("gateway/src/impedance.cpp")
cpp.insert_before(
    "static std::string local_time(double t, const char* fmt) {\n",
    "// A measurement's time as two header lines, in the written time's form (interfaces.md, Section 37.1): \"KEY: <ISO\n"
    "// 8601 local time with its UTC offset>\" and \"KEY_unix: <Unix seconds>\", so that a reader takes the Unix seconds\n"
    "// without parsing the ISO text.\n"
    "static std::vector<std::string> measured_lines(const std::string& key, double t) {\n"
    "    return {key + \": \" + csv_time_iso(t), key + \"_unix: \" + csv_time_unix(t)};\n"
    "}\n\n",
    "measured_lines")
cpp.replace(
    "        \"impedance sweep, run \" + std::to_string(g_device_run) + \", measured \" +\n"
    "            local_time(g_device_t, \"%Y-%m-%dT%H:%M:%S\"),\n",
    "        \"impedance sweep, run \" + std::to_string(g_device_run),\n",
    "the sweep's title without its time")
cpp.replace(
    "    // the time the file is written (interfaces.md, Section 37); a sweep over frequency has no time zero\n"
    "    for (const std::string& line : csv_time_lines(csv_time_now(), std::nan(\"\"))) out.push_back(line);\n",
    "    // when it was measured and when the file is written, each as ISO 8601 and as Unix seconds (interfaces.md,\n"
    "    // Section 37); a sweep over frequency has no time zero\n"
    "    for (const std::string& line : measured_lines(\"measured\", g_device_t)) out.push_back(line);\n"
    "    for (const std::string& line : csv_time_lines(csv_time_now(), std::nan(\"\"))) out.push_back(line);\n",
    "the sweep's measured lines")
cpp.replace(
    "    std::string note = \"free-air run \" + std::to_string(g_ts_free.run) + \", measured \" +\n"
    "                       local_time(g_ts_free.measured_at, \"%Y-%m-%dT%H:%M:%S\");\n"
    "    if (g_ts_has_loaded) {\n"
    "        note += \"; loaded run \" + std::to_string(g_ts_loaded.run) + \", measured \" +\n"
    "                local_time(g_ts_loaded.measured_at, \"%Y-%m-%dT%H:%M:%S\");\n"
    "    }\n"
    "    *text = ts_csv_text(g_ts_cfg, g_ts_res, note);\n"
    "    // the time the file is written (interfaces.md, Section 37), after the title line, in the file's own line ends\n"
    "    const size_t eol = text->find('\\n');\n"
    "    if (eol != std::string::npos) {\n"
    "        const char* nl = eol > 0 && (*text)[eol - 1] == '\\r' ? \"\\r\\n\" : \"\\n\";\n"
    "        text->insert(eol + 1, csv_time_header(csv_time_now(), std::nan(\"\"), \"# \", nl));\n"
    "    }\n",
    "    std::string note = \"free-air run \" + std::to_string(g_ts_free.run);\n"
    "    std::vector<std::string> times = measured_lines(\"free_air_measured\", g_ts_free.measured_at);\n"
    "    if (g_ts_has_loaded) {\n"
    "        note += \"; loaded run \" + std::to_string(g_ts_loaded.run);\n"
    "        for (const std::string& line : measured_lines(\"loaded_measured\", g_ts_loaded.measured_at))\n"
    "            times.push_back(line);\n"
    "    }\n"
    "    *text = ts_csv_text(g_ts_cfg, g_ts_res, note);\n"
    "    // when the runs were measured and when the file is written, each as ISO 8601 and as Unix seconds (interfaces.md,\n"
    "    // Section 37), after the title line, in the file's own line ends\n"
    "    const size_t eol = text->find('\\n');\n"
    "    if (eol != std::string::npos) {\n"
    "        const char* nl = eol > 0 && (*text)[eol - 1] == '\\r' ? \"\\r\\n\" : \"\\n\";\n"
    "        std::string head;\n"
    "        for (const std::string& line : times) head += \"# \" + line + nl;\n"
    "        text->insert(eol + 1, head + csv_time_header(csv_time_now(), std::nan(\"\"), \"# \", nl));\n"
    "    }\n",
    "the Thiele-Small CSV's measured lines")
cpp.save()

# ---- frontend/web/fra_decay.js ---------------------------------------------------------------------------------------
dec = Doc("frontend/web/fra_decay.js")
dec.replace(
    "            const head = [`* Decay view of the FRA page's measurement ${fileStem(r.run)} (run ${r.run})`,\n"
    "                          `* View: ${VIEW_NAMES[r.view] || r.view}`,\n",
    "            // when it is written, as ISO 8601 and as Unix seconds, after the title (interfaces.md, Section 37)\n"
    "            const head = [`* Decay view of the FRA page's measurement ${fileStem(r.run)} (run ${r.run})`,\n"
    "                          ...CsvTime.header(CsvTime.now(), NaN, \"* \"),\n"
    "                          `* View: ${VIEW_NAMES[r.view] || r.view}`,\n",
    "the decay CSV's written lines")
dec.save()

# ---- frontend/checks/fra_decay_render_check.py -----------------------------------------------------------------------
chk = Doc("frontend/checks/fra_decay_render_check.py")
chk.insert_before(
    "        # a refusal on the message line\n",
    "        # its written time as ISO 8601 and as Unix seconds after the title (interfaces.md, Section 37)\n"
    "        times = dict(s[2:].split(\": \", 1) for s in heads[1:3] if \": \" in s)\n"
    "        try:\n"
    "            back = datetime.datetime.fromisoformat(times[\"written\"]).timestamp()\n"
    "            same = abs(back - float(times[\"written_unix\"])) < 5e-4\n"
    "        except (KeyError, ValueError):\n"
    "            same = False\n"
    "        check(\"  'written' and 'written_unix' after the title, the ISO text reading back as the Unix seconds\",\n"
    "              same, \"; \".join(heads[1:3]))\n",
    "the check of the decay CSV's written lines")
chk.replace("import asyncio\nimport json\n", "import asyncio\nimport datetime\nimport json\n", "import datetime")
chk.save()

# ---- gateway/checks/data/impedance_service.json ----------------------------------------------------------------------
ref_path = root / "gateway" / "checks" / "data" / "impedance_service.json"
ref_text = ref_path.read_text(encoding="utf-8")
ref = json.loads(ref_text)
t0 = ref["t0"]


def dump_settings(text, obj):
    """The json.dumps keyword arguments (and the trailing text) that give back `text` from `obj` exactly."""
    for indent in (None, 1, 2, 4):
        for seps in ((", ", ": "), (",", ":"), (",", ": ")):
            for ascii_ in (True, False):
                kw = dict(indent=indent, separators=seps, ensure_ascii=ascii_)
                out = json.dumps(obj, **kw)
                for tail in ("", "\n", "\r\n"):
                    if out + tail == text:
                        return kw, tail
    raise SystemExit("impedance_service.json: no json.dumps settings give the file back unchanged")


TITLE = re.compile(r"# impedance sweep, run (\d+), measured (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\r?\n)")
local0 = (dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(seconds=int(t0 // 1))).astimezone(
    dt.timezone(dt.timedelta(minutes=OFFSET_MIN))).strftime("%Y-%m-%dT%H:%M:%S")
count = [0]


def fix(s):
    if "# impedance sweep, run " not in s or "\n# measured_unix: " in s:
        return s
    m = TITLE.search(s)
    if not m or s.count("\n# written: ") != 1:
        raise SystemExit("impedance_service.json: a sweep CSV without its title's time or one written line")
    if m.group(2) != local0:
        raise SystemExit(f"impedance_service.json: a sweep measured at {m.group(2)}, not at t0 ({local0})")
    nl = m.group(3)
    s = s[:m.start()] + f"# impedance sweep, run {m.group(1)}{nl}" + s[m.end():]
    a = s.index("\n# written: ") + 1
    s = s[:a] + f"# measured: {iso(t0)}{nl}# measured_unix: {unix(t0)}{nl}" + s[a:]
    count[0] += 1
    return s


def walk(x):
    if isinstance(x, dict):
        return {k: walk(v) for k, v in x.items()}
    if isinstance(x, list):
        return [walk(v) for v in x]
    return fix(x) if isinstance(x, str) else x


kw, tail = dump_settings(ref_text, ref)
new_ref = walk(ref)
if count[0]:
    ref_path.write_text(json.dumps(new_ref, **kw) + tail, encoding="utf-8", newline="")
print(f"gateway/checks/data/impedance_service.json: {count[0]} sweep CSVs given their measured lines "
      f"({iso(t0)}, {unix(t0)})")

# ---- notes/framework/interfaces.md, Section 37 -----------------------------------------------------------------------
itf = Doc("notes/framework/interfaces.md")
RULE = ("Every other time a CSV's header states is given the same way, as a line `KEY: <ISO>` and a line "
        "`KEY_unix: <Unix seconds>`, so that a reader takes the Unix seconds without parsing the ISO text: the "
        "impedance sweep's `measured`, and the Thiele-Small file's `free_air_measured` and `loaded_measured` "
        "(Section 37.2). The pair stands in the header only. A row keeps its own time columns, such as the Meters "
        "log's `time_utc` and the impedance spot CSV's `time_utc` and `time_s`.")
itf.insert_before("### 37.2 Where the fields go\n", wrap(RULE) + "\n\n", "Section 37.1's rule")
start = itf.text.index("- the impedance page's files: `/impedance/result.csv`")
end = itf.text.index("- the Calibration page's parts (`/calibration/PART.csv`)", start)
bullet = " ".join(itf.text[start:end].split())
if "`measured_unix`" not in bullet:
    bullet = bullet.replace(
        "`/impedance/ts.csv` after its title line,",
        "`/impedance/ts.csv` after its title line, each with its measurement's time as well (`measured` and "
        "`measured_unix`; in `ts.csv` `free_air_measured` and `free_air_measured_unix` and, with a loaded run, "
        "`loaded_measured` and `loaded_measured_unix`, the run numbers staying in its note),")
    if "`measured_unix`" not in bullet:
        raise SystemExit("interfaces.md: the impedance bullet is not as expected")
    itf.text = itf.text[:start] + wrap(bullet, rest="  ") + "\n" + itf.text[end:]
    print("notes/framework/interfaces.md: Section 37.2's impedance files")
else:
    print("notes/framework/interfaces.md: Section 37.2's impedance files: made already")
start = itf.text.index("- the pages' own CSVs: the FRA page's result,")
end = itf.text.index("\n\n", start) + 1
bullet = " ".join(itf.text[start:end].split())
if "`fra_decay.js`" not in bullet:
    bullet = bullet.replace(
        "before their first line; none of these is a time series,",
        "before their first line, and the FRA page's decay views (`fra_decay.js`) after their title line as `* ` "
        "lines, the comment mark of their REW-style header; none of these is a time series,")
    if "`fra_decay.js`" not in bullet:
        raise SystemExit("interfaces.md: the pages' bullet is not as expected")
    itf.text = itf.text[:start] + wrap(bullet, rest="  ") + "\n" + itf.text[end:]
    print("notes/framework/interfaces.md: Section 37.2's decay CSV")
else:
    print("notes/framework/interfaces.md: Section 37.2's decay CSV: made already")
CHECKS = ("The measurement times of the impedance sweep's CSV are in `impedance_check.cpp`'s reference CSVs, which "
          "`notes/framework/scripts_archive/csv_time/edit_header_unix_times.py` updated, and the decay views' CSV in "
          "`frontend/checks/fra_decay_render_check.py` (its two time lines after the title, the ISO text reading back "
          "as the Unix seconds). The Thiele-Small file's measured lines have no check of their own.")
a = itf.text.index("### 37.4 Checks\n")
b = itf.text.find("\n## ", a)
if CHECKS[:60] in itf.text[a:b]:
    print("notes/framework/interfaces.md: Section 37.4's checks: made already")
else:
    end = itf.text.index("\n\n", a + len("### 37.4 Checks\n") + 1)
    itf.text = itf.text[:end] + "\n\n" + wrap(CHECKS) + itf.text[end:]
    print("notes/framework/interfaces.md: Section 37.4's checks")
itf.save()
