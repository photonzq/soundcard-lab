"""Notes for the fix of the channel lists that send channel 1 while empty (frontend/web/app.js, listChannel): plan
Section 86.3's paragraph on the fault written as fixed and Section 86.6's bullet that asked for the fix removed, in
framework_plan.md and in presets/section86.md alike, and a sentence in interfaces.md, Section 8.3, item 6. Each old
text must occur exactly once in each file. The plan and interfaces.md keep their CRLF line ends.

Run:  python fix_trigger_channel_notes.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

PLAN_EDITS = [
    ("The inventory also found a fault of its own. A main page opened afresh sends the scope's settings before it has\n"
     "filled its trigger channel list, so the empty list sends channel 1 and the gateway's trigger channel falls back to it\n"
     "whenever a main page is loaded (`app.js`: the first state's branch calls `sendScope` before `setOptions($(\"tchan\"),\n"
     "…)`). It is listed here because a preset that sets another trigger channel would be undone by it.\n",
     "The inventory also found a fault of its own, since fixed. A main page opened afresh sent the scope's settings before\n"
     "it had filled its trigger channel list, so the empty list sent channel 1 and the gateway's trigger channel fell back\n"
     "to it whenever a main page was loaded: the first state's branch of `frontend/web/app.js` calls `sendScope` before it\n"
     "fills the list. The spectrum's cross pair and the spectrogram's channel had the same default while no input was open\n"
     "and their lists stayed empty. A preset that set other channels would have been undone by it. The page now sends the\n"
     "gateway's channel while a list is empty (`listChannel` in `app.js`), as it already sent the gateway's value for a\n"
     "number field it could not read, and `frontend/checks/page_logic_check.js` checks the three on a page loaded afresh\n"
     "and with no input open.\n"),
    ("- **The trigger channel's fault fixed** (Section 86.3), or a preset's trigger channel is undone whenever a main page\n"
     "  is loaded.\n",
     ""),
]

IFACE_EDITS = [
    ("so that it is remembered as one closed with the box.",
     "so that it is remembered as one closed with the box. A channel list that is still empty, before the page's first "
     "state or while no input is open, sends the gateway's channel, not channel 1: the main page's trigger channel, the "
     "spectrogram's channel and the spectrum's cross pair (`listChannel` in `app.js`; framework_plan.md, Section 86.3)."),
]


def apply(path, edits, crlf):
    raw = path.read_bytes().decode("utf-8")
    text = raw.replace("\r\n", "\n") if crlf else raw
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:70]!r}")
        text = text.replace(old, new)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path.name)


def main():
    root = Path(sys.argv[1]) / "notes" / "framework"
    apply(root / "framework_plan.md", PLAN_EDITS, True)
    apply(Path(__file__).resolve().parent / "section86.md", PLAN_EDITS, False)
    apply(root / "interfaces.md", IFACE_EDITS, True)


if __name__ == "__main__":
    main()
