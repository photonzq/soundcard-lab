"""One-off edit, kept in the archive (plan Section 159.37), run after edit_gateway_service_announce.py: the gateway's
service registers each standing request once, so that a failed registration is said once and not every half second.
Run from the repository root."""
from pathlib import Path

p = Path("android/src/scm/app/GatewayService.java")
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
old1 = """    private boolean announcing;
"""
new1 = """    private boolean announcing;
    private boolean announceTried;  // the request standing was registered once, or failed once: not tried again
"""
old2 = """            if (request != null && registration == null) register(new String(request, StandardCharsets.UTF_8));
            else if (request == null && registration != null) withdraw();"""
new2 = """            if (request != null && registration == null && !announceTried) {
                announceTried = true;
                register(new String(request, StandardCharsets.UTF_8));
            } else if (request == null) {
                announceTried = false;
                if (registration != null) withdraw();
            }"""
for o, n in [(old1, new1), (old2, new2)]:
    assert s.count(o) == 1, o[:40]
    s = s.replace(o, n)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("ok")
