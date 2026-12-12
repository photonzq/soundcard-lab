"""The checks start the gateway and the package's launcher with --local-only: they reach the page on this computer
only, and a program listening on the network makes Windows's firewall ask about each new program path (a worktree's
build, a package unpacked into a fresh folder). Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:70]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("frontend/checks/gateway_cmd.py", [(
'''    """[executable, ...]: the gateway to start, without its --port argument, serving the pages of this checkout
    (frontend/web), whichever checkout the gateway was built from."""
    return [str(gateway_exe()), "--web", str(Path(__file__).resolve().parents[1] / "web")]''',
'''    """[executable, ...]: the gateway to start, without its --port argument, serving the pages of this checkout
    (frontend/web), whichever checkout the gateway was built from. --local-only: the checks open the page on this
    computer, and a gateway listening on the network (its default) makes Windows's firewall ask about each new build."""
    return [str(gateway_exe()), "--local-only", "--web", str(Path(__file__).resolve().parents[1] / "web")]''')])
for f in ("packaging/package_check_linux.py", "packaging/package_check_windows.py"):
    patch(f, [(
'''    p = subprocess.Popen([str(exe), "--no-browser", "--shared", "--port", str(port)], stdout=log,''',
'''    # --local-only: the page on this computer, and no firewall question about the freshly unpacked gateway
    p = subprocess.Popen([str(exe), "--no-browser", "--shared", "--local-only", "--port", str(port)], stdout=log,''')])
