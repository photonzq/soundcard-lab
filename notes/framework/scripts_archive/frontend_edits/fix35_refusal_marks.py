"""After the engine's refusals were made to name the setting (main, 712e234), the pages cannot recognise a refusal by
its wording any more: the gateway marks every refused reply it stores with "refused: ", from the command's status, so
that the pages show it in the error colour (usability review 2.1, 2.2, 2.6). Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("gateway.py", [
    ('''    def _forget(self, slot):''',
     '''    def _said(self, r):
        """An engine reply as the pages show it: a refusal marked "refused: " from the command's status, since the
        engine's refusals name the setting at fault and share no wording (usability review 2.1, 2.6)."""
        return r["reply"] if self._ok(r) else f"refused: {r['reply'] or 'status ' + str(r['status'])}"

    def _forget(self, slot):'''),
    ('''        self.scope_cfg["message"] = r["reply"]''', '''        self.scope_cfg["message"] = self._said(r)'''),
    ('''        msg = r["reply"]''', '''        msg = self._said(r)'''),
    ('''            msg += "; " + r2["reply"]''', '''            msg += "; " + (r2["reply"] if self._ok(r2) else "cross-spectrum " + self._said(r2))'''),
    ('''                say("demod", f"demodulator {j + 1}: {r['reply']}")''',
     '''                say("demod", f"demodulator {j + 1}: {self._said(r)}")'''),
    ('''                say("pll", f"PLL {j + 1}: {r['reply']}")''', '''                say("pll", f"PLL {j + 1}: {self._said(r)}")'''),
    ('''                say("fast", f"fast demodulator {j + 1}: {r['reply']}")''',
     '''                say("fast", f"fast demodulator {j + 1}: {self._said(r)}")'''),
    ('''                say("ctl", f"controller: {r['reply']}")''', '''                say("ctl", f"controller: {self._said(r)}")'''),
    ('''            t["message"] = r["reply"] or f"status {r['status']}"
            _log(f"tone error: {t['message']}")''',
     '''            t["message"] = self._said(r)
            _log(f"tone error: {t['message']}")'''),
    ('''            if self._ok(r):
                s["on"] = False
                s["applied_db"] = None
            s["message"] = r["reply"]
            return''',
     '''            if self._ok(r):
                s["on"] = False
                s["applied_db"] = None
            s["message"] = self._said(r)
            return'''),
    ('''                s["info"] = r["results"][2]
                self.source_playing |= 1 << k
            s["message"] = r["reply"]''',
     '''                s["info"] = r["results"][2]
                self.source_playing |= 1 << k
            s["message"] = self._said(r)'''),
])
