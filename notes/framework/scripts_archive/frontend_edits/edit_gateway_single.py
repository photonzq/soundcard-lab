import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''        mode = "single" if self.scope_state == "armed" else self.scope_cfg["mode"]''',
    '''        # Single: the engine's single mode takes one triggered trace. Free-running has no trigger, so Single there
        # runs the free mode and stops after the first trace (in _send_engine_traces), as an oscilloscope does.
        if self.scope_state == "armed":
            mode = "free" if self.scope_cfg["mode"] == "free" else "single"
        else:
            mode = self.scope_cfg["mode"]''')
rep('''            if r.flag_set & L.RESF_STOPPED and self.scope_state != "stopped":
                self.scope_state = "stopped"
                self.state_dirty = True''', '''            if self.scope_state == "armed" and (r.flag_set & L.RESF_STOPPED or self.scope_cfg["mode"] == "free"):
                self.scope_state = "stopped"
                self.state_dirty = True
                if not r.flag_set & L.RESF_STOPPED:  # free-running Single: the first trace, then the scope stops
                    self._spawn(self._cmd(L.CMD_SCOPE_OFF))''')
p.write_text(s, encoding="utf-8")
print("gateway: Single in free-running mode")
