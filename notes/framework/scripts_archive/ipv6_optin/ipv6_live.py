"""Live check of the gateway's IPv6 listening, opt-in (gateway/src/listen_address.h; interfaces.md, Section 8.9).

Starts the gateway with no engine on a port of its own, once per case, asks for the page at 127.0.0.1 and at [::1],
and stops it with POST /shutdown. Cases: IPv4 alone without the option (--local-only, and the default every-interface
0.0.0.0), --local-only --ipv6, --host :: (both families on one socket), --host ::1 and [::1], an IPv6 address this
computer does not have (2001:db8::5, the documentation prefix of RFC 3849: CivetWeb's reason printed), and --ipv6 with
one IPv4 address (refused before the server starts). Each check prints ok or FAIL, its name, value and reference.

    python ipv6_live.py <gateway program> [--port 8931]
"""
import argparse
import subprocess
import sys
import time
import urllib.request

FAILED = []


def check(name, ok, value, reference):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}")
    if not ok:
        FAILED.append(name)


def status_at(host, port):
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/", timeout=1) as r:
            return r.status
    except OSError as e:
        return type(e).__name__


def shutdown(host, port):
    req = urllib.request.Request(f"http://{host}:{port}/shutdown", data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except OSError as e:
        return type(e).__name__


def run(exe, args, port, want4, want6, ask_host):
    """Start the gateway with args; True/False for each family whether the page answered; its output."""
    p = subprocess.Popen([exe, "--port", str(port), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL)
    t0 = time.monotonic()
    s4 = s6 = None
    while time.monotonic() - t0 < 10 and p.poll() is None:
        s = status_at(ask_host, port)
        if s == 200:
            break
        time.sleep(0.2)
    if p.poll() is None:
        s4, s6 = status_at("127.0.0.1", port), status_at("[::1]", port)
        code = shutdown(ask_host, port)
        try:
            p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        stopped = code == 200
    else:
        stopped = None
    out = p.stdout.read().decode("utf-8", "replace")
    return s4, s6, p.returncode, stopped, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gateway")
    ap.add_argument("--port", type=int, default=8931)
    a = ap.parse_args()
    port = a.port

    cases = [
        ("--local-only (IPv4 alone, as before)", ["--local-only"], "127.0.0.1", 200, "URLError"),
        ("no option, every interface (IPv4 alone, as before)", [], "127.0.0.1", 200, "URLError"),
        ("--local-only --ipv6", ["--local-only", "--ipv6"], "127.0.0.1", 200, 200),
        ("--host :: (every interface, IPv6 and IPv4)", ["--host", "::"], "127.0.0.1", 200, 200),
        ("--ipv6 (every interface, IPv6 and IPv4)", ["--ipv6"], "127.0.0.1", 200, 200),
        ("--host ::1 (IPv6 alone)", ["--host", "::1"], "[::1]", "URLError", 200),
        ("--host [::1] (IPv6 alone)", ["--host", "[::1]"], "[::1]", "URLError", 200),
    ]
    for title, args, ask, want4, want6 in cases:
        print(title)
        s4, s6, rc, stopped, out = run(a.gateway, args, port, want4, want6, ask)
        check("the page at 127.0.0.1", s4 == want4, s4, want4)
        check("the page at [::1]", s6 == want6, s6, want6)
        check("POST /shutdown stopped it (exit code)", stopped is True and rc == 0, rc, 0)
        for line in out.splitlines():
            if "open http" in line or "on the network" in line:
                print("    log:", line.split("] ", 1)[-1] if "] " in line else line)
        if args == ["--local-only", "--ipv6"]:
            want = f"open http://127.0.0.1:{port}/ or http://[::1]:{port}/ (this computer only)"
            check("the gateway names both addresses", want in out, "present" if want in out else "absent", want)
        if args[:2] == ["--host", "::1"]:
            want = f"open http://[::1]:{port}/ (this computer only)"
            check("the gateway names the bracketed address", want in out, "present" if want in out else "absent", want)

    print("an IPv6 address this computer does not have (2001:db8::5)")
    p = subprocess.run([a.gateway, "--port", str(port), "--host", "2001:db8::5"], capture_output=True, timeout=30)
    out = (p.stdout + p.stderr).decode("utf-8", "replace")
    line = next((l for l in out.splitlines() if "could not listen" in l), "")
    check("the gateway ends with exit code 1", p.returncode == 1, p.returncode, 1)
    check("it says where it could not listen", f"could not listen on [2001:db8::5]:{port}: " in line, line.strip(),
          "the server could not listen on [2001:db8::5]:PORT: <CivetWeb's reason>")
    check("CivetWeb's reason is in the line", "cannot bind" in line, "cannot bind" in line, True)

    print("--ipv6 with one IPv4 address")
    p = subprocess.run([a.gateway, "--port", str(port), "--host", "192.168.1.20", "--ipv6"], capture_output=True,
                       timeout=30)
    out = (p.stdout + p.stderr).decode("utf-8", "replace").strip()
    check("refused with exit code 2", p.returncode == 2, p.returncode, 2)
    check("before the server starts, with the reason", out.startswith("--ipv6 adds IPv6"), out, "--ipv6 adds IPv6 ...")

    print("all checks passed" if not FAILED else f"FAILED: {', '.join(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
