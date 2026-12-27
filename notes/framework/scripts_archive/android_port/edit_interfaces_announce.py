"""Adds Section 27.8 to the interface notes (notes/framework/interfaces.md), before Section 28: the gateway's
announcement through the app on Android and the IPv6 addresses there (plan Section 159.37). Writes nothing unless the
anchor occurs once and 27.8 is absent; keeps the file's own line endings. Argument: the repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
path = root / "notes" / "framework" / "interfaces.md"
text = path.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
t = text.replace("\r\n", "\n")

anchor = "\n## 28. The input's controls\n"
section = """
### 27.8 The gateway's announcement through the app on Android, and its IPv6 addresses there

The NDK has no mDNS interface, so on Android the app registers the gateway's announcement (Section 8.9) with Android's
responder, `NsdManager` (framework_plan.md, Sections 159.35 and 159.37). `libgateway.so` exports two calls for it,
which the app's bridge finds with `dlsym` while its process runs the gateway, as it finds `scm_gateway_stop`:

- `int scm_gateway_announce_request(char* name, int capacity)`: the request standing, the instance name cut to
  `capacity - 1` bytes of UTF-8 and zero-terminated, and the port the gateway took as the return value; 0 while there
  is none, before the announcement starts and after the gateway withdraws it at its end.
- `void scm_gateway_announce_outcome(int kind, const char* got, const char* reason)`: the registration's outcome, which
  the gateway writes as the console line the other systems write: kind 1 with the name Android announced (another than
  the one asked for when that was taken: "announced as"), kind 2 with the reason it failed. Ignored once the request is
  withdrawn; the app then writes the withdrawal on the console itself.

The app gives the gateway two variables in its environment: `SCM_APP_ANNOUNCES=1`, without which a gateway on Android
says that only the app can announce it (as from adb's shell), and `SCM_DEVICE_NAME`, the name the user gave the phone,
the HOST of the instance name "soundcardlab on HOST". The service is `_http._tcp` with the TXT entries `txtvers=1` and
`path=/`, as on the computers. Android chooses the phone's host name itself, so the start line names no `HOST.local`
address.

The app's tickbox "IPv6 as well" passes `--ipv6`, for every network and for this phone only, as the gateway takes it.
An installed app may not read `/proc/net/if_inet6`, so where the file cannot be opened the gateway on Android takes its
IPv6 addresses from the kernel's list over netlink (`RTM_GETADDR`, without binding the socket), with the same rule:
global and unique-local addresses of universe scope that are not temporary, tentative, deprecated or duplicate.
"""
if "\n### 27.8 " in t:
    sys.exit("27.8 is there already: nothing written")
if t.count(anchor) != 1:
    sys.exit("the anchor is not there once: nothing written")
t = t.replace(anchor, section + anchor)
path.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("interfaces.md: Section 27.8 added")
