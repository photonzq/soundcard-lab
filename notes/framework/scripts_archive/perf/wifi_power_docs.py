"""How to switch off Wi-Fi power saving, in the installation notes (the user's request after the performance review):
the package READMEs for Linux and Windows ("Opening the page from another device"), the engine README's Linux set-up
(step 6) and BUILDING.md; and the math font suggestion in the Linux package README's requirements. Measured on the Linux
machine: the idle round trip over Wi-Fi went from 69 ms on average (303 ms at worst) to 7 ms (71 ms) with
NetworkManager's power saving off; the cable gave 2 ms (8 ms). Exact text replacements in each file's own line endings;
skips a file whose text is already there. Run from the repository root:

    python notes/framework/scripts_archive/perf/wifi_power_docs.py
"""
import sys

LINUX_PKG_WIFI = """  and open http://127.0.0.1:8765/ there.

  Over Wi-Fi, a wireless card that saves power sleeps between packets, so a page waits up to a few hundred
  milliseconds whenever little is being sent (measured idle: 69 ms on average and 303 ms at worst with power saving
  on, 7 ms and 71 ms with it off, 2 ms over a cable). The live traces keep the card awake, but a click on a quiet page
  waits for it. On a computer on mains power, switch it off for every Wi-Fi connection (NetworkManager, as on Ubuntu,
  Debian, Fedora and most desktops):
    printf '[connection]\\nwifi.powersave = 2\\n' | sudo tee /etc/NetworkManager/conf.d/wifi-powersave-off.conf
    sudo systemctl restart NetworkManager
  or for one connection only (nmcli connection show lists the names; 2 means off, 3 on):
    sudo nmcli connection modify "<connection name>" 802-11-wireless.powersave 2
    sudo nmcli connection up "<connection name>"
  The device that opens the page may save power too: on a laptop on mains power, set its wireless adapter to maximum
  performance.
"""

LINUX_PKG_MATH = """  Without them the program still measures; the engine names the missing tool, its package and what is lost.
  Suggested: a math font for the formulas in the pages' explanations (fonts-lmodern on Ubuntu and Debian, stix-fonts
  on Fedora, otf-latinmodern-math on Arch). Without one the browser draws them with the system's fonts, and their
  brackets do not stretch.
"""

WINDOWS_PKG_WIFI = """  and open http://127.0.0.1:8765/ there.

  Over Wi-Fi, a wireless adapter that saves power sleeps between packets, so a page waits up to a few hundred
  milliseconds whenever little is being sent; the live traces keep it awake, but a click on a quiet page waits for it.
  On a computer on mains power, set the adapter to maximum performance where Windows offers it: Control Panel, Power
  Options, Change plan settings, Change advanced power settings, Wireless Adapter Settings, Power Saving Mode, Maximum
  Performance. Some adapters offer a power-saving setting of their own instead, in Device Manager, the adapter's
  Advanced tab. The device that opens the page may save power too.
"""

ENGINE_STEP = """### 6. Wi-Fi power saving, when the page is opened over Wi-Fi (suggested)

A wireless card that saves power sleeps between packets, so a page opened from another computer over Wi-Fi waits up to
a few hundred milliseconds whenever little is being sent. On the Linux machine of these notes the idle round trip went
from 69 ms on average (303 ms at worst) to 7 ms (71 ms) with NetworkManager's power saving off; a cable gave 2 ms
(8 ms). The live traces keep the card awake, but a click on a quiet page waits for it. On a computer on mains power,
switch it off for every Wi-Fi connection:

```bash
printf '[connection]\\nwifi.powersave = 2\\n' | sudo tee /etc/NetworkManager/conf.d/wifi-powersave-off.conf
```

```bash
sudo systemctl restart NetworkManager
```

or for one connection only (`nmcli connection show` lists the names; 2 means off, 3 on):

```bash
sudo nmcli connection modify "<connection name>" 802-11-wireless.powersave 2 && sudo nmcli connection up "<connection name>"
```

The file in `conf.d` is read after Ubuntu's own `default-wifi-powersave-on.conf` (the names are read in alphabetical
order), so it wins without that file being edited. `iw dev <device> get power_save` (package `iw`) shows the state.

"""

BUILDING_OLD = "then open `http://127.0.0.1:8765/` there)."
BUILDING_NEW = ("then open `http://127.0.0.1:8765/` there). Over Wi-Fi, switch off the wireless card's power saving on the "
                "computer that runs the gateway (the package READMEs and `engine/README.md`, Linux set-up step 6, show "
                "how): with it on, a quiet page waited up to 300 ms for the card to wake.")

EDITS = [
    ("packaging/README-linux.txt", "  and open http://127.0.0.1:8765/ there.\n", LINUX_PKG_WIFI, "wifi.powersave = 2"),
    ("packaging/README-linux.txt",
     "  Without them the program still measures; the engine names the missing tool, its package and what is lost.\n",
     LINUX_PKG_MATH, "fonts-lmodern"),
    ("packaging/README-windows.txt", "  and open http://127.0.0.1:8765/ there.\n", WINDOWS_PKG_WIFI, "Wireless Adapter Settings"),
    ("engine/README.md", "## Building and checking on Linux\n", ENGINE_STEP + "## Building and checking on Linux\n",
     "### 6. Wi-Fi power saving"),
    ("BUILDING.md", BUILDING_OLD, BUILDING_NEW, "wireless card's power saving"),
]


def main():
    texts = {}
    for path, old, new, marker in EDITS:
        t = texts.get(path) or open(path, encoding="utf-8", newline="").read()
        if marker in t:
            print(f"{path}: already there ({marker})")
            texts[path] = t
            continue
        eol = "\r\n" if "\r\n" in t else "\n"
        o, n = old.replace("\n", eol), new.replace("\n", eol)
        if t.count(o) != 1:
            sys.exit(f"{path}: {t.count(o)} matches of {old[:60]!r}; nothing written")
        texts[path] = t.replace(o, n)
    for path, t in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(t)
        print(f"{path} written")


if __name__ == "__main__":
    main()
