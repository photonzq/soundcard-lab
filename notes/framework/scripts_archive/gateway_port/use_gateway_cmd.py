"""The live checks of frontend/checks start the gateway through gateway_cmd.gateway_command(), so that SCM_GATEWAY_BIN
runs them against the compiled gateway (framework_plan.md, Section 36): each "[sys.executable, str(FRONTEND /
"gateway.py")]" becomes "gateway_command()" and the module imports it. end_to_end_check.py's --gateway-bin sets the
variable. Files already edited are left alone.
Run from the repository root:  python notes/framework/scripts_archive/gateway_port/use_gateway_cmd.py .
"""
import re
import sys
from pathlib import Path

CHECKS = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks"
OLD = '[sys.executable, str(FRONTEND / "gateway.py")]'
NEW = "gateway_command()"
IMPORT = "from gateway_cmd import gateway_command  # noqa: E402\n"

for path in sorted(CHECKS.glob("*.py")):
    if path.name in ("gateway_cmd.py", "end_to_end_check.py"):  # the latter edited by hand (--gateway-bin)
        continue
    text = path.read_text(encoding="utf-8")
    n = text.count(OLD + ' + ["--port"') + text.count(OLD + ', "--port"')
    if OLD[:-1] not in text:
        continue
    # [sys.executable, gateway.py, "--port", p] -> gateway_command() + ["--port", p]
    text = re.sub(re.escape(OLD[:-1]) + r', ("--port"[^\]]*)\]', NEW + r' + [\1]', text)
    if OLD[:-1] in text:
        print(f"{path.name}: a use of gateway.py left as it is")
    if IMPORT not in text:
        # after the last top-level "from ... import" or "import" line
        lines = text.split("\n")
        last = max(i for i, l in enumerate(lines) if re.match(r"(from \S+ import |import )", l))
        lines.insert(last + 1, IMPORT.rstrip("\n"))
        text = "\n".join(lines)
    # the check's own folder is first on Python's path when it runs, so gateway_cmd imports as it is
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"{path.name}: edited")
