"""The engine as seen by a client: discovery through the directory mapping, the state record and the events of the
control mapping, client registration and commands through the command mapping, and the stream mappings
(notes/framework/interfaces.md, Sections 2 to 5)."""
import os
import threading
import time

import numpy as np

from . import atomics
from . import layout as L
from .shm import Mapping

# The directory mapping's fixed name (interfaces.md, Sections 3 and 27.1): instance 1's.
DIRECTORY_NAME = "Local\\scm-engine" if os.name == "nt" else f"/scm-{os.getuid()}-engine"


def directory_name(instance=1):
    """The directory mapping of an instance of the program (framework_plan.md, Section 148): DIRECTORY_NAME for
    instance 1, with "-<k>" added for instance k from 2 on, as the engine's --instance names it."""
    return DIRECTORY_NAME if instance <= 1 else f"{DIRECTORY_NAME}-{int(instance)}"


def process_running(pid):
    """Whether a process of this number runs: on Windows its handle's exit code, elsewhere signal 0 (a process of
    another user counts too). Number 0, which an engine writes into its directory when it stops, never runs."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = wintypes.DWORD()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class EngineGone(Exception):
    pass


def _text(b):
    return b.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def _seq_copy(mapping, seq_offset, data_offset, nbytes, attempts=1000):
    """Copy a record under its sequence count (Eq. 8 of the plan): retry while the count is odd or changes."""
    seq_addr = mapping.address(seq_offset)
    for _ in range(attempts):
        s1 = atomics.load_u64(seq_addr)
        if s1 & 1:
            continue
        data = mapping.copy(data_offset, nbytes)
        atomics.fence()
        if atomics.load_u64(seq_addr) == s1:
            return data
    return None


def asio_sizes(lo, hi, preferred, granularity):
    """An ASIO driver's buffer sizes in frames as the pages offer them (interfaces.md, Section 17.6; the gateway's
    device list gives the same): every power of two from the smallest to the largest for a granularity of -1; the one
    size for 0; for steps, the smallest, the largest, the preferred and the powers of two between that the steps reach.
    Empty when the sizes are not known (a driver not described, or not ASIO)."""
    if lo <= 0 or hi < lo:
        return []
    if granularity == 0:
        return [preferred if lo <= preferred <= hi else lo]
    out = {lo, hi}
    if lo <= preferred <= hi:
        out.add(preferred)
    p = 1
    while p <= hi:
        if p >= lo and (granularity < 0 or (p - lo) % granularity == 0):
            out.add(p)
        p *= 2
    return sorted(out)


class DeviceList:
    """The engine's device list mapping (interfaces.md, Section 17.6): every active capture and render endpoint."""

    def __init__(self, name):
        self.name = name
        self.map = Mapping(name)
        hdr = self.map.view(L.DEVICE_LIST_HEADER, 0)[0]
        if bytes(hdr["magic"]) != L.MAGIC_DEVICES or int(hdr["layout_version"]) != L.DEVICES_VERSION:
            self.map.close()
            raise ValueError(f"{name}: not a device list of version {L.DEVICES_VERSION}")
        self.capacity = int(hdr["capacity"])

    def read(self):
        """(refreshes, list of dicts), or None if the copy was overtaken too often."""
        nbytes = L.DEVICE_LIST_HEADER.itemsize - L.DEVICE_LIST_COUNT + self.capacity * L.DEVICE_RECORD.itemsize
        data = _seq_copy(self.map, L.DEVICE_LIST_SEQ, L.DEVICE_LIST_COUNT, nbytes)
        if data is None:
            return None
        count = int(np.frombuffer(data, dtype="<u4", count=1, offset=0)[0])
        refreshes = int(np.frombuffer(data, dtype="<u8", count=1, offset=32 - L.DEVICE_LIST_COUNT)[0])
        recs = np.frombuffer(data, dtype=L.DEVICE_RECORD, count=min(count, self.capacity),
                             offset=L.DEVICE_LIST_HEADER.itemsize - L.DEVICE_LIST_COUNT)
        out = [{"direction": "input" if int(r["direction"]) == 0 else "output", "id": _text(bytes(r["id"])),
                "name": _text(bytes(r["name"])), "default": bool(r["is_default"]), "rate": int(r["mix_rate"]),
                "channels": int(r["mix_channels"]), "format": L.FORMATS.get(int(r["mix_format"]), "?"),
                "exclusive": int(r["exclusive_formats"]) > 0, "in_use": bool(r["in_use"]),
                "rates": [f for b, f in enumerate(L.DEVICE_RATES) if int(r["exclusive_rates"]) >> b & 1],
                "backend": L.DEVICE_BACKENDS.get(int(r["backend"]), "?"),
                "sizes": asio_sizes(int(r["asio_min_size"]), int(r["asio_max_size"]),
                                    int(r["asio_preferred_size"]), int(r["asio_granularity"])),
                "preferred_size": int(r["asio_preferred_size"])} for r in recs]
        return refreshes, out

    def close(self):
        self.map.close()


class StreamMapping:
    """One stream slot's mapping: the stream header, the block records and the interleaved float32 samples."""

    def __init__(self, name):
        self.map = Mapping(name)
        hdr = self.map.view(L.STREAM_HEADER, 0)[0]
        if bytes(hdr["magic"]) != L.MAGIC_STREAM or int(hdr["layout_version"]) != L.LAYOUT_VERSION:
            raise ValueError(f"{name}: not a stream mapping of this layout")
        if int(hdr["sample_type"]) != L.SAMPLE_TYPE_FLOAT32:
            raise ValueError(f"{name}: unknown sample type")
        self.name = name
        self.generation = int(hdr["generation"])
        self.rate = int(hdr["sample_rate"])
        self.channels = int(hdr["channels"])
        self.capacity = int(hdr["capacity_frames"])
        self.largest_write = int(hdr["largest_write_frames"])
        self.block_capacity = int(hdr["block_capacity"])
        self.samples = self.map.view("<f4", int(hdr["samples_offset"]), self.capacity * self.channels).reshape(
            self.capacity, self.channels)
        self.blocks = self.map.view(L.BLOCK_RECORD, int(hdr["blocks_offset"]), self.block_capacity)
        self.write_count_addr = self.map.address(L.STREAM_RING + L.RING_WRITE_COUNT)
        self.block_count_addr = self.map.address(L.STREAM_BLOCK_COUNT)

    def write_count(self):
        return atomics.load_u64(self.write_count_addr)

    def block_count(self):
        return atomics.load_u64(self.block_count_addr)

    def close(self):
        self.samples = None
        self.blocks = None
        self.map.close()


class Engine:
    def __init__(self, client_name="client", instance=1):
        self.client_name = client_name
        self.instance = instance  # the engine of this instance (directory_name)
        self.dir = self.ctl = self.cmd = None
        self.client = -1
        self._beat_stop = threading.Event()
        self._beat_thread = None
        self._lock = threading.Lock()

    # ---- connection ----------------------------------------------------------------------------------------------

    def connect(self):
        """Find the engine and register as a client. Raises EngineGone if no engine runs."""
        try:
            self.dir = Mapping(directory_name(self.instance))
        except FileNotFoundError as e:
            raise EngineGone("no engine directory") from e
        data = _seq_copy(self.dir, L.DIRECTORY_SEQUENCE, 0, L.ENGINE_DIRECTORY.itemsize)
        if data is None:
            raise EngineGone("directory busy")
        d = np.frombuffer(data, dtype=L.ENGINE_DIRECTORY)[0]
        if bytes(d["magic"]) != L.MAGIC_DIRECTORY or int(d["layout_version"]) != L.DIRECTORY_VERSION:
            raise EngineGone("directory of another layout")
        self.pid = int(d["engine_pid"])
        # A crashed engine leaves its mappings behind on Linux, and an engine that stopped leaves process number 0 in a
        # directory a client still holds: neither is an engine to attach to (interfaces.md, Section 2, rule 5).
        if not process_running(self.pid):
            raise EngineGone("the engine named in the directory has stopped")
        try:
            self.ctl = Mapping(_text(bytes(d["control_mapping"])))
            self.cmd = Mapping(_text(bytes(d["command_mapping"])))
        except FileNotFoundError as e:
            raise EngineGone("the engine named in the directory has stopped") from e
        h = self.ctl.view(L.CONTROL_HEADER, 0)[0]
        if bytes(h["magic"]) != L.MAGIC_CONTROL or int(h["layout_version"]) != L.LAYOUT_VERSION:
            raise EngineGone("control mapping of another layout")
        if int(h["engine_pid"]) != self.pid:
            raise EngineGone("control mapping of another engine")
        self.state_offset = int(h["state_offset"])
        self.events_offset = int(h["events_offset"])
        self.heartbeat_ms = int(h["heartbeat_interval_ms"])
        eh = self.ctl.view(L.EVENT_RING_HEADER, self.events_offset)[0]
        self.event_capacity = int(eh["capacity"])
        self.event_records_offset = self.events_offset + 128
        c = self.cmd.view(L.COMMAND_HEADER, 0)[0]
        if bytes(c["magic"]) != L.MAGIC_COMMAND or int(c["layout_version"]) != L.COMMAND_VERSION:
            raise EngineGone("command mapping of another layout")
        self.record_capacity = int(c["record_capacity"])
        self.client_capacity = int(c["client_capacity"])
        self.clients_offset = int(c["clients_offset"])
        self.records_offset = int(c["records_offset"])
        self._claim_client()
        self._beat_stop.clear()
        self._beat_thread = threading.Thread(target=self._beat, daemon=True)
        self._beat_thread.start()
        self._last_heartbeat = (self.heartbeat(), time.monotonic())
        return self

    def _claim_client(self):
        for i in range(self.client_capacity):
            off = self.clients_offset + i * L.CLIENT_SLOT.itemsize
            if atomics.cas_u32(self.cmd.address(off + L.CLIENT_IN_USE), 0, 1):
                slot = self.cmd.view(L.CLIENT_SLOT, off)
                slot["pid"] = os.getpid()
                slot["name"] = self.client_name.encode("utf-8")[:47]
                atomics.fetch_add_u64(self.cmd.address(off + L.CLIENT_HEARTBEAT), 1)
                self.client = i
                return
        raise EngineGone("no free client slot")

    def _beat(self):
        off = self.clients_offset + self.client * L.CLIENT_SLOT.itemsize + L.CLIENT_HEARTBEAT
        while not self._beat_stop.wait(0.2):
            try:
                atomics.fetch_add_u64(self.cmd.address(off), 1)
            except Exception:
                return

    def close(self):
        self._beat_stop.set()
        if self._beat_thread:
            self._beat_thread.join(timeout=1)
        if self.cmd is not None and self.client >= 0:
            off = self.clients_offset + self.client * L.CLIENT_SLOT.itemsize + L.CLIENT_IN_USE
            atomics.store_u32(self.cmd.address(off), 0)
        for m in (self.cmd, self.ctl, self.dir):
            if m is not None:
                m.close()
        self.dir = self.ctl = self.cmd = None
        self.client = -1

    # ---- state and events ------------------------------------------------------------------------------------------

    def heartbeat(self):
        return atomics.load_u64(self.ctl.address(L.CONTROL_HEARTBEAT))

    def alive(self):
        """False once the heartbeat has not changed for three heartbeat intervals."""
        beat, since = self._last_heartbeat
        now_beat, now = self.heartbeat(), time.monotonic()
        if now_beat != beat:
            self._last_heartbeat = (now_beat, now)
            return True
        return now - since < 3 * self.heartbeat_ms / 1000.0

    def state(self):
        data = _seq_copy(self.ctl, self.state_offset + L.STATE_RECORD_SEQ, self.state_offset + L.STATE_RECORD_FIELDS,
                         L.STATE_FIELDS.itemsize)
        if data is None:
            return None
        return np.frombuffer(data, dtype=L.STATE_FIELDS)[0].copy()

    def event_count(self):
        return atomics.load_u64(self.ctl.address(self.events_offset + L.EVENT_RING_COUNT))

    def events(self, first):
        """Events numbered from `first` up to now that are complete and still in the ring, as dictionaries."""
        out = []
        count = self.event_count()
        first = max(first, count - self.event_capacity + 1 if count >= self.event_capacity else 0)
        for i in range(first, count):
            off = self.event_records_offset + (i & (self.event_capacity - 1)) * L.EVENT_RECORD.itemsize
            seq_addr = self.ctl.address(off)
            if atomics.load_u64(seq_addr) != i + 1:
                continue
            data = self.ctl.copy(off, L.EVENT_RECORD.itemsize)
            atomics.fence()
            if atomics.load_u64(seq_addr) != i + 1:
                continue
            e = np.frombuffer(data, dtype=L.EVENT_RECORD)[0]
            out.append({"number": i, "code": int(e["code"]), "name": L.EVENT_NAMES.get(int(e["code"]), "?"),
                        "stream": int(e["stream"]), "index": int(e["index"]), "session": int(e["session"]),
                        "arg0": int(e["arg0"]), "arg1": int(e["arg1"])})
        return out, count

    def stream(self, slot):
        """Open the stream mapping of a slot, from the name in the state record."""
        st = self.state()
        if st is None:
            raise EngineGone("state record busy")
        s = st["streams"][slot]
        if not int(s["in_use"]):
            raise ValueError(f"stream slot {slot} is not in use")
        return StreamMapping(_text(bytes(s["stream_mapping"])))

    # ---- commands ----------------------------------------------------------------------------------------------------

    def stop_now(self):
        """Latch Stop without acquiring the command lock or reserving a record."""
        return atomics.fetch_add_u64(self.cmd.address(L.COMMAND_STOP_REQUESTED), 1) + 1

    def stop_state(self):
        resumed = atomics.load_u64(self.cmd.address(L.COMMAND_STOP_RESUMED))
        requested = atomics.load_u64(self.cmd.address(L.COMMAND_STOP_REQUESTED))
        return requested, requested != resumed

    def command(self, code, target=0, args=(), iargs=(), text="", timeout=2.0):
        """Send a command and wait for its result: a dictionary with status, result_code, results and reply."""
        with self._lock:
            reserved = self.cmd.address(L.COMMAND_RESERVED_COUNT)
            done = self.cmd.address(L.COMMAND_DONE_COUNT)
            t0 = time.monotonic()
            # reserve only while the ring has room, check and reservation in one step, as command_submit does
            # (race_audit.md, RACE-10)
            while True:
                number = atomics.load_u64(reserved)
                if number - atomics.load_u64(done) < self.record_capacity and \
                        atomics.cas_u64(reserved, number, number + 1):
                    break
                if time.monotonic() - t0 > timeout:
                    raise TimeoutError("command ring full")
                time.sleep(0.001)
            off = self.records_offset + (number & (self.record_capacity - 1)) * L.COMMAND_RECORD.itemsize
            atomics.store_u64(self.cmd.address(off + L.RECORD_SEQ), 0)
            atomics.fence()
            atomics.store_u32(self.cmd.address(off + L.RECORD_STATUS), L.CS_PENDING)
            rec = self.cmd.view(L.COMMAND_RECORD, off)
            rec["client"] = self.client
            rec["code"] = code
            rec["target"] = target
            rec["result_code"] = 0
            a = np.zeros(8)
            a[:len(args)] = args
            rec["args"] = a
            ia = np.zeros(4, dtype=np.int64)
            ia[:len(iargs)] = iargs
            rec["iargs"] = ia
            rec["results"] = np.zeros(4)
            rec["text"] = text.encode("utf-8")[:63]
            rec["reply"] = b""
            atomics.fence()
            atomics.store_u64(self.cmd.address(off + L.RECORD_SEQ), number + 1)
            seq = self.cmd.address(off + L.RECORD_SEQ)
            # only a later command's reservation changes the seq written above: then the result is lost, said at once
            # and never copied torn (command_poll; race_audit.md, RACE-12)
            lost = {"status": L.CS_LOST, "result_code": -1, "results": [float("nan")] * 4,
                    "reply": "result lost: later commands took its record"}
            while True:
                st = atomics.load_u32(self.cmd.address(off + L.RECORD_STATUS))
                if atomics.load_u64(seq) != number + 1:
                    return lost
                if st != L.CS_PENDING:
                    r = np.frombuffer(self.cmd.copy(off, L.COMMAND_RECORD.itemsize), dtype=L.COMMAND_RECORD)[0]
                    atomics.fence()
                    if atomics.load_u64(seq) != number + 1:
                        return lost
                    return {"status": st, "result_code": int(r["result_code"]), "results": [float(x) for x in r["results"]],
                            "reply": _text(bytes(r["reply"]))}
                if time.monotonic() - t0 > timeout:
                    raise TimeoutError("no answer from the engine")
                time.sleep(0.001)
