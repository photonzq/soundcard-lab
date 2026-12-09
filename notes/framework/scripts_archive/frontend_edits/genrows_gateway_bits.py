r"""frontend/gateway.py: the slots' bits of code 43 follow the generator filter commands the engine accepted, until the
next status reads them again, so that a row removed or converted is not shown as filtered for up to a second after
its filter was switched off. Keeps line endings. Usage: python genrows_gateway_bits.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/gateway.py"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""                self.gf[slot] = {"blocks": d["blocks"], "design": d, "key": key, "tried": None}
                return self._gf_say(slot, "every block bypassed: plays unfiltered")
""", """                self.gf[slot] = {"blocks": d["blocks"], "design": d, "key": key, "tried": None}
                self._gf_bit(slot, False)
                return self._gf_say(slot, "every block bypassed: plays unfiltered")
"""),
("""            self.gf[slot] = {"blocks": d["blocks"], "design": d, "key": key, "tried": None}
            return self._gf_say(slot, f"applied: {d['summary']}" + notes)
""", """            self.gf[slot] = {"blocks": d["blocks"], "design": d, "key": key, "tried": None}
            self._gf_bit(slot, True)
            return self._gf_say(slot, f"applied: {d['summary']}" + notes)
"""),
("""            self.gf.pop(slot, None)
            return self._gf_say(slot, "off")
""", """            self.gf.pop(slot, None)
            self._gf_bit(slot, False)
            return self._gf_say(slot, "off")

    def _gf_bit(self, slot, on):
        \"\"\"A slot's bit of code 43 as an accepted command leaves it, until the next status reads it again.\"\"\"
        if self.gf_bits is not None:
            f = 1 << GF.SLOTS[slot]
            self.gf_bits = (self.gf_bits | f) if on else (self.gf_bits & ~f)
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
