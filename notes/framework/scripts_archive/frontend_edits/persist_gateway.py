"""The gateway's side of the scope's persistence (interfaces.md, Section 23): layout.py, results.py, gateway.py."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:80])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("frontend/scm_client/layout.py", [(
    """CMD_SPECTRUM_CROSS, CMD_SPECTRUM_HOLD = 37, 38
""", """CMD_SPECTRUM_CROSS, CMD_SPECTRUM_HOLD = 37, 38
# The scope's persistence (interfaces.md, Section 23): code 39, the result kind of slot "persist" (bytes, width x
# height per channel), its flags and its metadata at byte 152 of the buffer header (PersistResultInfo, results_layout.h).
CMD_PERSIST_SET = 39
RES_PERSIST = 8
PERSIST_ON, PERSIST_PER_SAMPLE, PERSIST_SECONDS = 1 << 0, 1 << 1, 1 << 2
PERSIST_MIN_SIZE, PERSIST_MAX_WIDTH, PERSIST_MAX_HEIGHT, PERSIST_MAX_CHANNELS = 16, 1600, 800, 8
PERSIST_INFO_OFFSET = 152
PERSIST_INFO = _struct([
    ("width", "<u4", 0), ("height", "<u4", 4), ("flags", "<u4", 8), ("generation", "<u4", 12), ("records", "<u8", 16),
    ("skipped", "<u8", 24), ("length", "<f8", 32), ("fade", "<f8", 40), ("tag", "<f8", 48), ("dropped", "<u8", 56)], 64)
""")])

edit("frontend/scm_client/results.py", [(
    """            ch, pts = int(hdr["channels"]), int(hdr["points"])
            # A lock-in result (kind 4) and a filter result (kind 7) hold 64-bit values; max_points counts 32-bit
            # units (Sections 16.3 and 20.3).
            wide = int(hdr["kind"]) in (4, 7)
            n = min(ch * pts, cap // 2 if wide else cap)
            vals = np.frombuffer(self.map.copy(off + L.RESULT_BUFFER_HEADER_BYTES, (8 if wide else 4) * n),
                                 dtype="<f8" if wide else "<f4")
            atomics.fence()
            s2 = atomics.load_u64(seq)
            if s1 == s2 and s1 % 2 == 0 and s1 != 0 and n == ch * pts:
                return Result(hdr, vals.reshape(ch, pts), raw)""",
    """            ch, pts = int(hdr["channels"]), int(hdr["points"])
            # A lock-in result (kind 4) and a filter result (kind 7) hold 64-bit values; max_points counts 32-bit
            # units (Sections 16.3 and 20.3). A persistence picture (kind 8) holds bytes, four per 32-bit unit
            # (Section 23): its values come as channels x (4 points) bytes.
            kind = int(hdr["kind"])
            wide = kind in (4, 7)
            n = min(ch * pts, cap // 2 if wide else cap)
            if kind == L.RES_PERSIST:
                vals = np.frombuffer(self.map.copy(off + L.RESULT_BUFFER_HEADER_BYTES, 4 * n), dtype=np.uint8)
            else:
                vals = np.frombuffer(self.map.copy(off + L.RESULT_BUFFER_HEADER_BYTES, (8 if wide else 4) * n),
                                     dtype="<f8" if wide else "<f4")
            atomics.fence()
            s2 = atomics.load_u64(seq)
            if s1 == s2 and s1 % 2 == 0 and s1 != 0 and n == ch * pts:
                return Result(hdr, vals.reshape(ch, -1), raw)""")])

edit("frontend/gateway.py", [
    ("""KIND_OUT_SCOPE, KIND_OUT_SPECTRUM = 5, 6  # the generator page's preview (kind 4 is the lock-in's)
VIEWS = ("scope", "spectrum", "spectrogram", "out_scope", "out_spectrum", "lockin", "fra", "meters", "impedance", "filter", "calibration")
""", """KIND_OUT_SCOPE, KIND_OUT_SPECTRUM = 5, 6  # the generator page's preview (kind 4 is the lock-in's)
KIND_PERSIST = 7  # the scope's persistence picture (interfaces.md, Section 23.4)
PERSIST_HEAD = struct.Struct("<IIIIdd")  # after HEADER: width, height, generation, flags, traces counted, tag
PERSIST_RATE_HZ = 10.0  # pictures per second of capture, at most
VIEWS = ("scope", "spectrum", "spectrogram", "out_scope", "out_spectrum", "lockin", "fra", "meters", "impedance", "filter", "calibration", "persist")
"""),
    ("""        self.res_scope_n = self.res_spec_n = 0  # numbers of the results last read
        self.devices = None""", """        self.res_scope_n = self.res_spec_n = 0  # numbers of the results last read
        self.res_persist_n = 0
        # The scope's persistence as the main page set it (Section 23.4): the picture's size and each channel's level
        # range (FS) follow the page's plot; tag numbers the settings, so that a picture of older settings is not sent.
        self.persist_cfg = {"on": False, "count": "record", "length_by": "records", "length": 32.0, "width": 0,
                            "height": 0, "ranges": [], "message": "", "records": 0, "skipped": 0, "dropped": 0}
        self.persist_tag = 0
        self.devices = None"""),
    ("""        self.res_scope_n = self.res_spec_n = 0
        self.scope_res = self.spec_res = None
        self.fra_result_number = 0""", """        self.res_scope_n = self.res_spec_n = 0
        self.res_persist_n = 0
        self.scope_res = self.spec_res = None
        self.fra_result_number = 0"""),
    ("""        if self.scope_state == "stopped":
            await self._cmd(L.CMD_SCOPE_OFF)
        else:
            await self._scope_set()
        await self._spectrum_set()""", """        if self.scope_state == "stopped":
            await self._cmd(L.CMD_SCOPE_OFF)
            await self._persist_set()
        else:
            await self._scope_set()  # and the persistence
        await self._spectrum_set()"""),
    ("""        args, iargs = self._scope_args(mode)
        r = await self._cmd(L.CMD_SCOPE_SET, args=args, iargs=iargs)
        self._forget("scope")
        self.scope_cfg["message"] = self._said(r)
        self.state_dirty = True
""", """        args, iargs = self._scope_args(mode)
        r = await self._cmd(L.CMD_SCOPE_SET, args=args, iargs=iargs)
        self._forget("scope")
        self.scope_cfg["message"] = self._said(r)
        self.state_dirty = True
        if self.persist_cfg["on"]:
            await self._persist_set()  # new scope settings start the picture again (Section 23.4)

    async def _persist_set(self):
        \"\"\"Send the persistence settings to the engine (code 39), which clears the picture: one command per distinct
        level range among the channels, the last one carrying the new tag, so that only a picture of the complete
        settings goes to the pages.\"\"\"
        c = self.persist_cfg
        if self.results is None or "persist" not in self.results.slots:
            c["message"] = "persistence needs the engine" if c["on"] else ""
            self.state_dirty = True
            return
        self.persist_tag += 1
        tag = float(self.persist_tag)
        on = c["on"] and c["width"] >= L.PERSIST_MIN_SIZE and c["height"] >= L.PERSIST_MIN_SIZE and c["ranges"]
        if not on:
            r = await self._cmd(L.CMD_PERSIST_SET, args=(0.0, PERSIST_RATE_HZ, 0.0, 0.0, tag), iargs=(0, 0, 0, 0))
            c["message"] = self._said(r) if c["on"] else ""
            self.state_dirty = True
            return
        flags = L.PERSIST_ON | (L.PERSIST_PER_SAMPLE if c["count"] == "sample" else 0) | \\
            (L.PERSIST_SECONDS if c["length_by"] == "seconds" else 0)
        length = 0.0 if c["length_by"] == "infinite" else float(c["length"])
        groups = {}
        for ch, (lo, hi) in enumerate(c["ranges"][:L.PERSIST_MAX_CHANNELS]):
            groups[(lo, hi)] = groups.get((lo, hi), 0) | (1 << ch)
        items = list(groups.items())
        r = None
        for i, ((lo, hi), mask) in enumerate(items):
            last = i == len(items) - 1
            r = await self._cmd(L.CMD_PERSIST_SET, args=(length, PERSIST_RATE_HZ, lo, hi, tag if last else 0.0),
                                iargs=(int(c["width"]), int(c["height"]), flags, mask))
            if not self._ok(r):
                break
        c["message"] = self._said(r)
        c["records"] = c["skipped"] = c["dropped"] = 0
        self.state_dirty = True

    async def _persist_message(self, m):
        \"\"\"The main page's persistence settings: on or off, what a pixel counts, how long a trace stays, the picture's
        size (its plot's, in CSS pixels) and each channel's level range in full scale.\"\"\"
        c = self.persist_cfg
        if "on" in m:
            c["on"] = bool(m["on"])
        if m.get("count") in ("record", "sample"):
            c["count"] = m["count"]
        if m.get("length_by") in ("records", "seconds", "infinite"):
            c["length_by"] = m["length_by"]
        if "length" in m:
            c["length"] = min(max(_num(m["length"], c["length"]), 0.01), 1e6)
        if "width" in m:
            w = int(min(max(_num(m["width"], 0), L.PERSIST_MIN_SIZE), L.PERSIST_MAX_WIDTH))
            c["width"] = w - w % 4
        if "height" in m:
            c["height"] = int(min(max(_num(m["height"], 0), L.PERSIST_MIN_SIZE), L.PERSIST_MAX_HEIGHT))
        if isinstance(m.get("ranges"), list):
            ranges = []
            for pair in m["ranges"][:L.PERSIST_MAX_CHANNELS]:
                try:
                    lo, hi = float(pair[0]), float(pair[1])
                except (TypeError, ValueError, IndexError):
                    continue
                if math.isfinite(lo) and math.isfinite(hi) and lo < hi:
                    ranges.append((lo, hi))
            c["ranges"] = ranges
        await self._persist_set()

    async def _send_persist(self):
        \"\"\"The engine's newest persistence picture of the settings in force, to the pages that show the scope.\"\"\"
        if not self.persist_cfg["on"] or "persist" not in self.results.slots:
            return
        r = self.results.read("persist", self.res_persist_n)
        if r is None:
            return
        self.res_persist_n = r.number
        info = np.frombuffer(r.raw, dtype=L.PERSIST_INFO, count=1, offset=L.PERSIST_INFO_OFFSET)[0]
        if int(round(float(info["tag"]))) != self.persist_tag:
            return  # a picture of settings since replaced
        c = self.persist_cfg
        c["records"], c["skipped"], c["dropped"] = int(info["records"]), int(info["skipped"]), int(info["dropped"])
        w, h = int(info["width"]), int(info["height"])
        await self._send_frame("persist", HEADER.pack(KIND_PERSIST, r.channels, w * h, r.flag_set, r.x0, r.dx) +
                               PERSIST_HEAD.pack(w, h, int(info["generation"]), int(info["flags"]),
                                                 float(info["records"]), float(info["tag"])) +
                               np.ascontiguousarray(r.values, dtype=np.uint8).tobytes())
"""),
    ("""            await self._send_frame("scope", HEADER.pack(KIND_SCOPE, r.channels, r.points,
                                                        FLAG_MINMAX if r.flag_set & L.RESF_MINMAX else 0, r.x0, r.dx) +
                                   np.ascontiguousarray(r.values, dtype="<f4").tobytes())
        r = self.results.read("spectrum", self.res_spec_n)""", """            await self._send_frame("scope", HEADER.pack(KIND_SCOPE, r.channels, r.points,
                                                        FLAG_MINMAX if r.flag_set & L.RESF_MINMAX else 0, r.x0, r.dx) +
                                   np.ascontiguousarray(r.values, dtype="<f4").tobytes())
        await self._send_persist()
        r = self.results.read("spectrum", self.res_spec_n)"""),
    ("""             "filter": self._filter_state(),
             "input_message": self.input_message""", """             "filter": self._filter_state(),
             "persist": {k: v for k, v in self.persist_cfg.items() if k != "ranges"},
             "input_message": self.input_message"""),
    ("""        if kind == "scope":
            await self._scope_message(m)
""", """        if kind == "scope":
            await self._scope_message(m)
        elif kind == "persist":
            await self._persist_message(m)
"""),
])
print("ok")
