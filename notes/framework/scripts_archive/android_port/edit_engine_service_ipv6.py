"""One-off edit, kept in the archive (plan Section 159.37): the engine's service passes the activity's IPv6 choice on
to the gateway's service (EXTRA_IPV6). Run from the repository root."""
from pathlib import Path
p = Path("android/src/scm/app/EngineService.java")
s = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in s else "\n"; s = s.replace("\r\n", "\n")
for o, n in [
 ('    static final String EXTRA_PORT = "port";\n', '    static final String EXTRA_PORT = "port";\n    static final String EXTRA_IPV6 = "ipv6";\n'),
 ("        intent.putExtra(GatewayService.EXTRA_PORT, start.getIntExtra(EXTRA_PORT, GatewayService.DEFAULT_PORT));\n",
  "        intent.putExtra(GatewayService.EXTRA_PORT, start.getIntExtra(EXTRA_PORT, GatewayService.DEFAULT_PORT));\n"
  "        intent.putExtra(GatewayService.EXTRA_IPV6, start.getBooleanExtra(EXTRA_IPV6, false));\n")]:
    assert s.count(o) == 1, o
    s = s.replace(o, n)
p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("ok")
