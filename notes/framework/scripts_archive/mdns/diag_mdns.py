"""Plan Section 112.7: three ways to ask for _http._tcp.local, run on the Windows computer and on the Linux test
computer while a gateway announced itself: a one-shot query from a port of its own without the unicast bit (none
answered by Windows's DNS Client), the same with the bit that asks for a unicast answer (RFC 6762, Section 5.4;
answered), and a listener on port 5353 joined to the group that sends a standard query (answered). The querier's
functions are those of frontend/checks/mdns_live_check.py.

    python diag_mdns.py"""
import random, socket, struct, sys, time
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
    """Every record answered within the time to a one-shot query for (name, qtype), sent three times out of each
    interface from a port of its own."""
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
    packet = struct.pack("!6H", qid, 0, 1, 0, 0, 0) + encode_name(name) + struct.pack("!HH", qtype, 1)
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




def passive(seconds=3.0, name=SERVICE):
    """Listen on 5353 (shared), joined to the group, and send a standard query from that socket."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        try: s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except OSError: pass
    s.bind(("", 5353))
    for a in ["0.0.0.0"] + local_ipv4():
        try: s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton("224.0.0.251") + socket.inet_aton(a))
        except OSError as e: pass
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
    s.setblocking(False)
    packet = struct.pack("!6H", 0, 0, 1, 0, 0, 0) + encode_name(name) + struct.pack("!HH", T_PTR, 1)
    s.sendto(packet, MDNS)
    end = time.monotonic() + seconds; recs = []
    while time.monotonic() < end:
        try:
            while True:
                msg, src = s.recvfrom(9000)
                if struct.unpack("!H", msg[2:4])[0] & 0x8000:
                    try: recs += [(src[0],) + r for r in parse(msg)]
                    except Exception: pass
        except (BlockingIOError, OSError): pass
        time.sleep(0.02)
    s.close(); return recs

def qu(name=SERVICE, seconds=1.5):
    """A query with the unicast-response bit (RFC 6762, Section 5.4), from an ephemeral port."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
    s.bind(("", 0)); s.setblocking(False)
    packet = struct.pack("!6H", 0, 0, 1, 0, 0, 0) + encode_name(name) + struct.pack("!HH", T_PTR, 0x8001)
    s.sendto(packet, MDNS); end = time.monotonic() + seconds; recs = []
    while time.monotonic() < end:
        try:
            while True:
                msg, src = s.recvfrom(9000); recs += [(src[0],) + r for r in parse(msg)]
        except (BlockingIOError, OSError): pass
        time.sleep(0.02)
    s.close(); return recs

if __name__ == "__main__":
    print("local ipv4:", local_ipv4())
    r = query(SERVICE, T_PTR); print("legacy one-shot:", [(n, t, d) for n, t, d in r if t == T_PTR])
    r = qu(); print("QU:", [(a, n, d) for a, n, t, d in r if t == T_PTR])
    r = passive(); print("passive 5353:", sorted({(a, d) for a, n, t, d in r if t == T_PTR}))
