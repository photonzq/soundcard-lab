"""start.ps1: -LocalOnly passes --local-only to the gateway, which otherwise listens on every network interface.
Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8-sig"); bom = p.read_bytes().startswith(b"\xef\xbb\xbf")
    nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:70]); s = s.replace(o, n)
    p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("start.ps1", [
("""default browser once the gateway answers.
""", """default browser once the gateway answers. The gateway listens on every network interface, so other computers and
phones open the page at this computer's address (the gateway prints them); it asks no password, and -LocalOnly keeps
the page to this computer.
"""),
(""".PARAMETER Port
The gateway's port (default 8765); the page is http://127.0.0.1:<Port>/.
""", """.PARAMETER Port
The gateway's port (default 8765); the page is http://127.0.0.1:<Port>/ on this computer.

.PARAMETER LocalOnly
The page on this computer only (the gateway's --local-only); without it every device on this computer's networks can
open the page and control the instrument.
"""),
("""    [switch]$Shared,
    [string[]]$EngineArgs""", """    [switch]$Shared,
    [switch]$LocalOnly,
    [string[]]$EngineArgs"""),
("""$gateway = Start-Process -FilePath $gatewayExe -ArgumentList "--port", "$Port", "--web", "`"$web`"" -NoNewWindow -PassThru""",
 """$gatewayArgs = @("--port", "$Port", "--web", "`"$web`"")
if ($LocalOnly) { $gatewayArgs += "--local-only" }
$gateway = Start-Process -FilePath $gatewayExe -ArgumentList $gatewayArgs -NoNewWindow -PassThru"""),
])
