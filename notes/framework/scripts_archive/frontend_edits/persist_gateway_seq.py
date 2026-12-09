"""gateway.py: the page's number for its persistence settings, and the persistence sent to every new engine."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep('''PERSIST_HEAD = struct.Struct("<IIIIdd")  # after HEADER: width, height, generation, flags, traces counted, tag''',
    '''PERSIST_HEAD = struct.Struct("<IIIIdd")  # after HEADER: width, height, generation, flags, traces counted, page's number''')
rep('''                            "height": 0, "ranges": [], "message": "", "records": 0, "skipped": 0, "dropped": 0}''',
    '''                            "height": 0, "ranges": [], "message": "", "records": 0, "skipped": 0, "dropped": 0,
                            "seq": 0}  # seq: the page's number for these settings, sent back with each picture''')
rep('''        if self.scope_state == "stopped":
            await self._cmd(L.CMD_SCOPE_OFF)
            await self._persist_set()
        else:
            await self._scope_set()  # and the persistence
        await self._spectrum_set()''', '''        if self.scope_state == "stopped":
            await self._cmd(L.CMD_SCOPE_OFF)
        else:
            await self._scope_set()  # with the persistence, when it is on
        if self.scope_state == "stopped" or not self.persist_cfg["on"]:
            await self._persist_set()  # off as well: an engine may keep it on from an earlier gateway
        await self._spectrum_set()''')
rep('''        if isinstance(m.get("ranges"), list):''', '''        if "seq" in m:
            c["seq"] = _num(m["seq"], 0)
        if isinstance(m.get("ranges"), list):''')
rep('''                                                 float(info["records"]), float(info["tag"])) +''',
    '''                                                 float(info["records"]), float(c["seq"])) +''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
