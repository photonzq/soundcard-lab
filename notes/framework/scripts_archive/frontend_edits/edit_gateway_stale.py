import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''        r = await self._cmd(L.CMD_SCOPE_SET, args=args, iargs=iargs)
        self.scope_cfg["message"] = r["reply"]
        self.state_dirty = True''', '''        r = await self._cmd(L.CMD_SCOPE_SET, args=args, iargs=iargs)
        self._forget("scope")
        self.scope_cfg["message"] = r["reply"]
        self.state_dirty = True

    def _forget(self, slot):
        """Drop the results published before a command that changed the settings, so that the page and the readout
        never show a trace or an average of the old settings."""
        if self.results is None:
            return
        n = self.results.published(slot)
        if slot == "scope":
            self.res_scope_n, self.scope_res = n, None
        else:
            self.res_spec_n, self.spec_res = n, None''')
rep('''            msg += "; " + r2["reply"]
        c["hold"] = False
        c["message"] = msg''', '''            msg += "; " + r2["reply"]
        self._forget("spectrum")
        c["hold"] = False
        c["message"] = msg''')
rep('''            if action == "restart":
                await self._cmd(L.CMD_SPECTRUM_CLEAR)
            elif action in ("stop", "continue"):''', '''            if action == "restart":
                await self._cmd(L.CMD_SPECTRUM_CLEAR)
                self._forget("spectrum")
                c["hold"] = False
            elif action in ("stop", "continue"):''')
rep('''            out.update(info)''', '''            out.update(info)
            if self.results is not None:
                out["hold"] = bool(self.spec_cfg["hold"])  # the engine publishes a held average only if it has segments''')
p.write_text(s, encoding="utf-8")
print("gateway: stale results dropped, hold from the commands")
