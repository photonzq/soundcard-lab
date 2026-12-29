"""Amends notes/framework/android_main_screen.md and its figure for the user's choice of the native theme: Android's own
views in the device's dark theme, no panels, radii or button colours of the app's own, white for the address, and
colour only to mark states, from the project's palette (muted green #477A57 running or listening, muted red #9E403D
recording, grey #6F6F6F stopped or idle), and the IPv6 switch drawn on, its default for every network. Every anchor must occur once, else nothing is written; line endings kept.
Run from the repository's root: python <this script>
"""
import sys
from pathlib import Path

NOTE = "notes/framework/android_main_screen.md"
FIG = "notes/framework/figures/android_main_screen.svg"
EDITS = {
    NOTE: [
        ("""proposal for [MainActivity](../../android/src/scm/app/MainActivity.java). The layout, new controls and QR
sharing have not been implemented.""",
         """proposal for [MainActivity](../../android/src/scm/app/MainActivity.java). The layout, new controls and QR
sharing have not been implemented. The screen keeps the device's own theme, the user's choice of the review below."""),
        ("""*Left, stopped. Right, running. The names and console lines are examples. Port 8765 was busy, so the
gateway opened 8766. The QR button shows the proposed optional sharing action.*""",
         """*Left, stopped. Right, running. The names and console lines are examples. Port 8765 was busy, so the
gateway opened 8766. The QR button shows the proposed optional sharing action. The drawing uses the device's dark
theme; colour marks only the programs' states.*"""),
        ("""| Operation | Equal-width Start and Stop buttons, 48 dp high. Keep each in its own position when disabled. Blue for Start, a muted red for Stop. |""",
         """| Operation | Equal-width Start and Stop buttons, 48 dp high. Keep each in its own position when disabled. Use Android's own buttons in the device's theme, with no colours of the app's own. |"""),
        ("""Use 16 dp side margins and 10–14 dp between groups. Reduce the earlier 12 dp panel radius to **8 dp**
and use 5–6 dp on the smaller fields and actions. Favour simple dividers. Keep the fine grid in the
icon and leave the address background plain. The numbers, buttons and console text take priority
over decoration.""",
         """Use 16 dp side margins and 10–14 dp between groups. Draw no panels, backgrounds or rounded corners of
the app's own: the screen keeps the device's theme (`Theme.DeviceDefault`, dark), and thin dividers may
separate the groups. Keep the fine grid in the icon and leave the address background plain. The
numbers, buttons and console text take priority over decoration."""),
        ("""Start with the dark [web palette](../../frontend/web/style.css), using charcoal near `#202020` for the page,
`#2C2C2C` for the settings, a deeper neutral for the console, white for the address and `#479EF5` as the
action accent. Use blue, green and violet for the engine, gateway and app tags in the console. Leave
the message bodies in a light neutral. Preserve the actual log text for selection and copying.""",
         """Keep the theme's own colours for the page, the settings, the console and the controls, and white for
the address, which the user asked for. Use colour only to mark states, from the project's palette:
muted green `#477A57` for a program running or listening, muted red `#9E403D` for the recording dot,
and a grey `#6F6F6F` outline for a program stopped or idle. The console's program tags (engine,
gateway, app) stay in the theme's text colours. Preserve the actual log text for selection and copying."""),
        ("""   the status indicators, the recording dot and the console tags. Which of the two is the user's choice.""",
         """   the status indicators, the recording dot and the console tags. Which of the two is the user's choice. The user
   chose the native theme, and the sections above now say so; the console's tags stay in the theme's text colours,
   since the palette's colours are too dark for text on the dark theme."""),
    ],
    FIG: [
        ('<text x="192" y="75" class="small blue mid" letter-spacing="1.3">WEB INTERFACE</text>',
         '<text x="192" y="75" class="small label mid" letter-spacing="1.3">WEB INTERFACE</text>'),
        ('<rect x="16" y="52" width="352" height="148" rx="8" fill="#121920"/>',
         '<path d="M16 207h352M16 321h352M16 460h352" stroke="#3a3d41"/>'),
        ('<rect x="16" y="328" width="352" height="125" rx="8" fill="#2c2e31"/>', ''),
        ('<rect x="16" y="467" width="352" height="183" rx="8" fill="#12151a"/>', ''),
        ('<rect x="28" y="146" width="160" height="42" rx="6" fill="#284763"/>',
         '<rect x="28" y="146" width="160" height="42" rx="2" fill="#3a3d41"/>'),
        ('<rect x="196" y="146" width="160" height="42" rx="6" fill="#2c3845"/>',
         '<rect x="196" y="146" width="160" height="42" rx="2" fill="#3a3d41"/>'),
        ('<path fill="#102234" d="M71 283l12 7-12 7Z"/>\n      <text x="92" y="295" class="bold" style="fill:#102234">Start</text>',
         '<path fill="#f5f7fa" d="M71 283l12 7-12 7Z"/>\n      <text x="92" y="295" class="bold">Start</text>'),
        ('<rect x="251" y="284" width="12" height="12" rx="1.5" fill="#ffb4b0"/>\n      <text x="272" y="295" class="bold" style="fill:#ffb4b0">Stop</text>',
         '<rect x="251" y="284" width="12" height="12" rx="1.5" fill="#f5f7fa"/>\n      <text x="272" y="295" class="bold">Stop</text>'),
        ('<rect x="16" y="266" width="171" height="48" rx="8" fill="#7dbdff"/>',
         '<rect x="16" y="266" width="171" height="48" rx="2" fill="#3a3d41"/>'),
        ('<rect x="197" y="266" width="171" height="48" rx="8" fill="#333639"/>\n  <use xlink:href="#stop" opacity=".42"/>',
         '<rect x="197" y="266" width="171" height="48" rx="2" fill="#3a3d41" opacity=".42"/>\n  <use xlink:href="#stop" opacity=".42"/>'),
        ('<rect x="16" y="266" width="171" height="48" rx="8" fill="#333639"/>\n    <path fill="#9099a4" d="M71 283l12 7-12 7Z"/>',
         '<rect x="16" y="266" width="171" height="48" rx="2" fill="#3a3d41" opacity=".42"/>\n    <path fill="#9099a4" d="M71 283l12 7-12 7Z"/>'),
        ('<rect x="197" y="266" width="171" height="48" rx="8" fill="#482e30"/>',
         '<rect x="197" y="266" width="171" height="48" rx="2" fill="#3a3d41"/>'),
        ('<circle cx="43" cy="241" r="3.5" fill="#6ccb5f"/>', '<circle cx="43" cy="241" r="3.5" fill="#477A57"/>'),
        ('<circle cx="154" cy="241" r="3.5" fill="#6ccb5f"/>', '<circle cx="154" cy="241" r="3.5" fill="#477A57"/>'),
        ('<circle cx="280" cy="241" r="3.5" fill="none" stroke="#a8b3bf" stroke-width="1.5"/>',
         '<circle cx="280" cy="241" r="3.5" fill="none" stroke="#6F6F6F" stroke-width="1.5"/>'),
        ('<rect x="319" y="416" width="36" height="20" rx="10" fill="#69717c"/>\n      <circle cx="329" cy="426" r="7" fill="white"/>',
         '<rect x="319" y="416" width="36" height="20" rx="10" fill="#479ef5"/>\n      <circle cx="345" cy="426" r="7" fill="white"/>'),
        ('    .gateway { fill:#83debb }\n    .app { fill:#cab8f8 }',
         '    .gateway { fill:#9099a4 }\n    .app { fill:#9099a4 }\n    .engine { fill:#9099a4 }'),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != 1:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:70]!r}")
        data = data.replace(o, n)
    if path == FIG:
        # the console's engine tags take the neutral tag class, not the blue of the first proposal
        data = data.replace('<tspan class="blue">engine', '<tspan class="engine">engine')
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)
