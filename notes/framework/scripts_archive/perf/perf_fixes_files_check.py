"""files_live_check.py waits a second after sending its scope and spectrum settings before it looks for their results:
its wait for "frames of the new settings" cannot tell them from the old ones (480 values and 4097 bins are also the
defaults), so with the gateway's prompter states (the performance fixes) it could catch the old spectrum offered just
before the restart withdrew it, and take its snapshot without the spectrum. The spectrum restarts within two hops,
under 0.2 s at 48 kHz. Exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_fixes_files_check.py
"""
import sys

PATH = "frontend/checks/files_live_check.py"
OLD = (
    '        await page.send(type="spectrum", nfft=8192, window="hann", average="linear", length_by="unbounded")\n'
    '        # Frames of the new settings (480 values in 10 ms at 48 kHz, 4097 bins), then a state sent after them: before\n'
    '        # the new settings take effect, the spectrum of the old ones is offered and then withdrawn at the restart.\n'
    '        try:\n')
NEW = (
    '        await page.send(type="spectrum", nfft=8192, window="hann", average="linear", length_by="unbounded")\n'
    '        # Frames of the new settings (480 values in 10 ms at 48 kHz, 4097 bins), then a state sent after them: before\n'
    '        # the new settings take effect, the spectrum of the old ones is offered and then withdrawn at the restart.\n'
    '        # Those sizes are also the defaults, so the frames cannot tell the old settings from the new: a second first,\n'
    '        # in which the restart (within two hops, under 0.2 s) is over (performance_review.md).\n'
    '        await asyncio.sleep(1.0)\n'
    '        try:\n')


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in t else "\n"
    old, new = OLD.replace("\n", eol), NEW.replace("\n", eol)
    if t.count(old) != 1:
        sys.exit(f"{t.count(old)} matches; nothing written")
    open(PATH, "w", encoding="utf-8", newline="").write(t.replace(old, new))
    print(f"{PATH}: 1 edit")


if __name__ == "__main__":
    main()
