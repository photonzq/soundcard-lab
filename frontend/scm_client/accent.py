"""The user's Windows accent colour and its dark shades, read with UISettings.GetColorValue (interfaces.md, Section 9,
reference [U2]) through Windows PowerShell 5.1, which can load the Windows Runtime types. If that fails, every shade
falls back to #0F6CBD, Fluent 2 brandWeb 80 (reference [U3])."""
import subprocess

FALLBACK = "#0F6CBD"

_SCRIPT = (
    "[void][Windows.UI.ViewManagement.UISettings,Windows.UI.ViewManagement,ContentType=WindowsRuntime];"
    "$u=New-Object Windows.UI.ViewManagement.UISettings;"
    "foreach($t in 'Accent','AccentDark1','AccentDark2'){"
    "$c=$u.GetColorValue([Windows.UI.ViewManagement.UIColorType]::$t);"
    "'{0}=#{1:X2}{2:X2}{3:X2}' -f $t,$c.R,$c.G,$c.B}"
)


def read_accent():
    """{'Accent': '#RRGGBB', 'AccentDark1': ..., 'AccentDark2': ..., 'source': 'UISettings' or 'fallback'}"""
    out = {"Accent": FALLBACK, "AccentDark1": FALLBACK, "AccentDark2": FALLBACK, "source": "fallback"}
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
                           capture_output=True, text=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        got = {}
        for line in r.stdout.splitlines():
            if "=" in line:
                k, v = line.strip().split("=", 1)
                if k in out and len(v) == 7 and v.startswith("#"):
                    got[k] = v
        if len(got) == 3:
            out.update(got)
            out["source"] = "UISettings"
    except (OSError, subprocess.SubprocessError):
        pass
    return out
