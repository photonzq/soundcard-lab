"""Live check of the gateway's announcement by mDNS (notes/framework/framework_plan.md, Section 112; interfaces.md,
Section 8.9; gateway/src/announce.h).

It starts gateways of its own, without an engine, on every network interface (the announcement's case) and finds them
as any computer on the network would: by multicast DNS queries for _http._tcp.local, sent from a port of its own to
224.0.0.251:5353 with the bit that asks for a unicast answer (RFC 6762, Section 5.4), which comes back to that port.
Windows's DNS Client answered such queries but not the same query without the bit (framework_plan.md, Section
112.7), which RFC 6762, Section 6.7 has a responder answer too. For each gateway it checks the
console's lines that begin with "mDNS:", the service instance in the answers (its name, the SRV record's port and the
TXT entries txtvers=1 and path=/), and that the instance is gone once the gateway has shut down. It also checks
--no-mdns, --local-only, a name --mdns-name refuses, the default name "soundcardlab on HOST", and two gateways that ask
for the same name, of which the responder renames one, and both names gone once both have shut down.

    python frontend/checks/mdns_live_check.py

The gateway listens on the network here, so Windows's firewall may ask about a gateway at a new path; the check needs
only this computer, whatever the answer. A running engine is refused: the check's gateways would attach to it, and
their shutdown would stop it. SCM_GATEWAY_BIN chooses the build (gateway_cmd.py). Each check prints ok or FAIL, its
name, value, reference, error and tolerance."""
import os
import random
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

CHECKS = Path(__file__).resolve().parent
sys.path.insert(0, str(CHECKS))
from gateway_cmd import gateway_data_dir, gateway_exe  # noqa: E402

WEB = CHECKS.parent / "web"
MDNS = ("224.0.0.251", 5353)  # the mDNS group and port (RFC 6762, Section 3)
SERVICE = "_http._tcp.local"
T_PTR, T_TXT, T_SRV, T_A = 12, 16, 33, 1  # record types (RFC 1035, Section 3.2.2; RFC 2782 for SRV)

failed = 0
count = 0


def check(name, value, reference, ok=None):
    global failed, count
    ok = (value == reference) if ok is None else ok
    count += 1
    if not ok:
        failed += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}, error {0 if ok else 1}, "
          f"tolerance 0", flush=True)


# ---- a small mDNS querier ------------------------------------------------------------------------------------------

def encode_name(name):
    out = b""
    for label in name.rstrip(".").split("."):
        b = label.encode("utf-8")
        out += bytes([len(b)]) + b
    return out + b"\0"


def decode_name(msg, at):
    """The name at offset at (with compression pointers, RFC 1035, Section 4.1.4) and the offset after it."""
    labels, end, jumps = [], None, 0
    while True:
        n = msg[at]
        if n & 0xC0 == 0xC0:
            if end is None:
                end = at + 2
            at = ((n & 0x3F) << 8) | msg[at + 1]
            jumps += 1
            if jumps > 64:
                raise ValueError("a loop of name pointers")
            continue
        if n == 0:
            return ".".join(labels), (end if end is not None else at + 1)
        labels.append(msg[at + 1:at + 1 + n].decode("utf-8", "replace"))
        at += 1 + n


def parse(msg):
    """The records of every section of one DNS message: (name, type, data)."""
    qd, an, ns, ar = struct.unpack("!4H", msg[4:12])
    at, out = 12, []
    for _ in range(qd):
        _, at = decode_name(msg, at)
        at += 4
    for _ in range(an + ns + ar):
        name, at = decode_name(msg, at)
        rtype, _, _, rdlen = struct.unpack("!HHIH", msg[at:at + 10])
        at += 10
        rd = msg[at:at + rdlen]
        if rtype == T_PTR:
            data = decode_name(msg, at)[0]
        elif rtype == T_SRV:
            prio, weight, port = struct.unpack("!3H", rd[:6])
            data = (port, decode_name(msg, at + 6)[0])
        elif rtype == T_TXT:
            data, k = [], 0
            while k < len(rd):
                n = rd[k]
                data.append(rd[k + 1:k + 1 + n].decode("utf-8", "replace"))
                k += 1 + n
        elif rtype == T_A:
            data = socket.inet_ntoa(rd)
        else:
            data = rd
        out.append((name, rtype, data))
        at += rdlen
    return out


def local_ipv4():
    """This computer's IPv4 addresses, to send the queries out of each interface."""
    addrs = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            addrs.add(info[4][0])
    except OSError:
        pass
    return sorted(a for a in addrs if not a.startswith("127.") and not a.startswith("169.254."))


def query(name, qtype, seconds=1.5):
    """Every record answered within the time to a query for (name, qtype) that asks for unicast answers, sent three
    times out of each interface from a port of its own."""
    records = []
    socks = []
    for addr in [None] + local_ipv4():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)  # RFC 6762, Section 11
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        if addr:
            try:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(addr))
            except OSError:
                s.close()
                continue
        s.bind(("", 0))
        s.setblocking(False)
        socks.append(s)
    qid = random.randrange(1, 65535)
    # class IN (1) with the top bit set: the question asks for a unicast answer (RFC 6762, Section 5.4)
    packet = struct.pack("!6H", qid, 0, 1, 0, 0, 0) + encode_name(name) + struct.pack("!HH", qtype, 0x8001)
    end = time.monotonic() + seconds
    next_send, sends = 0.0, 0
    while time.monotonic() < end:
        now = time.monotonic()
        if sends < 3 and now >= next_send:
            for s in socks:
                try:
                    s.sendto(packet, MDNS)
                except OSError:
                    pass
            sends += 1
            next_send = now + 0.4
        for s in socks:
            try:
                while True:
                    msg, _ = s.recvfrom(9000)
                    try:
                        records += parse(msg)
                    except (ValueError, IndexError, struct.error):
                        pass
            except (BlockingIOError, OSError):
                pass
        time.sleep(0.02)
    for s in socks:
        s.close()
    return records


def same(a, b):
    return a.rstrip(".").lower() == b.rstrip(".").lower()


def find_instance(label):
    """(found, port, txt): the instance named label among the answers to _http._tcp.local, with its SRV and TXT."""
    full = f"{label}.{SERVICE}"
    recs = query(SERVICE, T_PTR)
    found = any(t == T_PTR and same(n, SERVICE) and same(d, full) for n, t, d in recs)
    srv = [d for n, t, d in recs if t == T_SRV and same(n, full)]
    txt = [d for n, t, d in recs if t == T_TXT and same(n, full)]
    if found and (not srv or not txt):  # not among the additional records: asked for directly
        more = query(full, T_SRV) + query(full, T_TXT)
        srv = srv or [d for n, t, d in more if t == T_SRV and same(n, full)]
        txt = txt or [d for n, t, d in more if t == T_TXT and same(n, full)]
    return found, (srv[0][0] if srv else None), (txt[0] if txt else None)


def instances():
    """Every instance label of _http._tcp.local in the answers."""
    out = set()
    for n, t, d in query(SERVICE, T_PTR):
        if t == T_PTR and same(n, SERVICE) and d.lower().endswith("." + SERVICE.lower()):
            out.add(d[: -len(SERVICE) - 1])
    return out


# ---- gateways --------------------------------------------------------------------------------------------------------

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Gateway:
    def __init__(self, *args):
        self.port = free_port()
        self.lines = []
        # a data folder of this check's own, never the user's (framework_plan.md, Section 185.18)
        cmd = [str(gateway_exe()), "--port", str(self.port), "--data-dir", str(gateway_data_dir()), "--web", str(WEB),
               *args]
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                  errors="replace")
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.lines.append(line.rstrip("\n"))

    def mdns_lines(self):
        return [l[l.index("mDNS:"):] for l in self.lines if "mDNS:" in l]

    def wait_line(self, *starts, seconds=10.0):
        """The first mDNS line that begins with one of starts, or None after the time."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for l in self.mdns_lines():
                if any(l.startswith(s) for s in starts):
                    return l
            time.sleep(0.05)
        return None

    def shutdown(self):
        """POST /shutdown: the gateway's own end, which withdraws the announcement first."""
        if self.p.poll() is None:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}/shutdown", data=b"{}", method="POST",
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=5).read()
            except OSError:
                pass
            try:
                self.p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()


def engine_running():
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe"], capture_output=True, text=True).stdout
        return "engine.exe" in out.lower()
    return subprocess.run(["pgrep", "-x", "engine"], capture_output=True).returncode == 0


def main():
    if engine_running():
        print("An engine runs on this computer: the check's gateways would attach to it and stop it at their end. "
              "Stop it first.")
        return 2
    tag = f"{os.getpid()}"
    name = f"soundcardlab check {tag}"

    print("A gateway with --mdns-name, on every interface")
    g = Gateway("--mdns-name", name)
    try:
        start = g.wait_line("mDNS: announcing")
        check("start line names the instance and the page", start is not None and f'"{name}"' in start
              and ".local:" in start, True)
        done = g.wait_line("mDNS: \"", "mDNS: not announced")
        check("the responder's outcome", done, f'mDNS: "{name}" is announced on the network')
        found, port, txt = find_instance(name)
        check("the instance answers _http._tcp.local", found, True)
        check("its SRV port is the gateway's", port, g.port)
        check("its TXT entries", sorted(txt or []), ["path=/", "txtvers=1"])
    finally:
        g.shutdown()
    time.sleep(1.0)  # the goodbye's records have a TTL of 0 (RFC 6762, Section 10.1); the responder stops answering
    check("gone after the gateway's shutdown", find_instance(name)[0], False)

    print("--no-mdns")
    g = Gateway("--no-mdns", "--mdns-name", name + " off")
    try:
        check("its line", g.wait_line("mDNS:"), "mDNS: not announced: --no-mdns switches it off")
        check("not among the answers", find_instance(name + " off")[0], False)
    finally:
        g.shutdown()

    print("--local-only")
    g = Gateway("--local-only")
    try:
        check("its line", g.wait_line("mDNS:"), "mDNS: not announced: the gateway listens on this computer only "
              "(--local-only)")
    finally:
        g.shutdown()

    print("A name --mdns-name refuses")
    p = subprocess.run([str(gateway_exe()), "--port", str(free_port()), "--mdns-name", "lab.pc"], capture_output=True,
                       text=True, timeout=20)
    check("exit code", p.returncode, 2)
    check("its reason", p.stdout.strip(), "--mdns-name lab.pc: the name holds a dot or a backslash; leave them out")

    print("The default name")
    g = Gateway()
    try:
        start = g.wait_line("mDNS: announcing")
        check("start line with soundcardlab on HOST", start is not None and '"soundcardlab on ' in start, True)
        outcome = g.wait_line("mDNS: \"", "mDNS: not announced")
        check("announced or renamed", outcome is not None and outcome.startswith('mDNS: "soundcardlab on '), True)
    finally:
        g.shutdown()

    print("Two gateways that ask for the same name")
    twin = f"soundcardlab twin {tag}"
    a = Gateway("--mdns-name", twin)
    b = None
    try:
        a.wait_line("mDNS: \"", "mDNS: not announced")
        b = Gateway("--mdns-name", twin)
        lb = b.wait_line("mDNS: \"", "mDNS: not announced")
        print(f"  (the second gateway's line: {lb})")
        time.sleep(1.0)
        labels = sorted(l for l in instances() if l.startswith(twin))
        print(f"  (instances found: {labels})")
        check("two instances under two names", len(labels), 2)
    finally:
        a.shutdown()
        if b is not None:
            b.shutdown()
    time.sleep(1.0)
    left = sorted(l for l in instances() if l.startswith(twin))
    check("both names gone after both shutdowns", left, [])

    print(f"\n{count - failed} of {count} checks passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
