"""framework_plan.md: the full test run on the Linux test computer at a2954c52 (linux_full_test.sh): Section 37.5 gets
the build without compiler warnings, the end-to-end suite against the run at 6791e2fd, and the package check; Section
98.8 gets fft_wisdom's first run through a package. Each paragraph is rewrapped at 120 columns with inline mathematics
and code kept whole. Run from the repository's root."""
import pathlib
import re
import textwrap


def rewrap(par, width=120, first="", rest=""):
    t = " ".join(par.split())
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    lines = textwrap.wrap(t, width, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                          break_on_hyphens=False)
    return "\n".join(l.replace("\x00", " ").replace("\x01", " ") for l in lines)


RUN = rewrap("""**A second run, with the build's warnings fixed.** At a2954c52 every test ran on the Linux test computer one after
another (`scripts_archive/linux_port/linux_full_test.sh`). The development build from scratch (`build.sh --fresh
--run-checks`) compiled 144 files without a compiler warning: the four of the runs before, `add_ipv6` defined but not
used on Linux and three format truncations in `rec_trigger_check`, were fixed where they arise
(`scripts_archive/linux_port/fix_linux_warnings.py`); all 43 check programs that run there passed. The end-to-end suite,
now 58 checks with the remote-control front end's `remote_live_check.py` and `remote_pages_follow_check.py`, passed 46
and failed 11, and `options_check.py` passed with the programs' paths. Against the run at 6791e2fd,
`lockin_end_to_end_check.py` passes, `arb_live_check.py` and `histogram_live_check.py` failed, as they had at ccc2e981
and not at 6791e2fd: the first read the 500 Hz tone of the file loaded before the recording's 800 Hz sidecar, the
second counted 36 860 samples where it asks 38 400, both a matter of when they read. `pages_header_check.py` also
finds the header's outline changed, by the remote-control mark `span#hdr-remote` that its expected outline lacks.
`loopback_page_check.py` read the loop differently from both runs before: output 1 heard on input 1 alone, at
$-4.7$ dB, and its FRA $-105$ dB near 1 kHz, so that the interface's cabling or gains had changed. The package
(`soundcardlab-0.1.0-a2954c5-linux-x86_64`) was built and passed `packaging/package_check_linux.py` in full, its
launcher running `fft_wisdom` before the engine each time (Section 98.8).""")

N98 = rewrap("""On the Linux test computer the package check ran `fft_wisdom` from the package before its cases: it measured the
9 lengths that the wisdom file there still lacked in 21.3 s, 20.89 s of them for 1 048 576 points, and a second run
said that every length was measured already; the launcher, starting the engine and the gateway in each case, ran it
again with nothing to measure, and every case passed (Section 37.5).""")

p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
anchor = "\n### 37.6 Setting up a Linux machine\n"
if s.count(anchor) != 1 or "**A second run, with the build's warnings fixed.**" in s:
    raise SystemExit("Section 37.6's heading not found once, or the paragraph is there already")
s = s.replace(anchor, "\n" + RUN + "\n" + anchor)
end98 = "Not run: the launcher and the start scripts themselves, which"
if s.count(end98) != 1:
    raise SystemExit("98.8's last paragraph not found once")
i = s.index(end98)
s = s[:i] + N98 + "\n\n" + s[i:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Sections 37.5 and 98.8 extended")
