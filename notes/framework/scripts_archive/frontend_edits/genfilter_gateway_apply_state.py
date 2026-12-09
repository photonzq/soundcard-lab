r"""frontend/gateway.py: Apply with no blocks is Off, a list that is not one is refused by the design, and a slot's `loaded` compares its output with the present one.
Usage: python genfilter_gateway_apply_state.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/gateway.py"
t = p.read_bytes().decode("utf-8")
old1 = '''        if not isinstance(blocks, list) or not blocks:\r\n            return await self._gf_off(slot)\r\n'''
new1 = '''        if blocks is None or blocks == []:  # nothing to apply: the same as Off\r\n            return await self._gf_off(slot)\r\n'''
assert t.count(old1) == 1
t = t.replace(old1, new1)
old2 = '''        filters = {}\r\n        for slot, f in GF.SLOTS.items():'''
new2 = '''        filters, key = {}, self._gf_output()\r\n        for slot, f in GF.SLOTS.items():'''
assert t.count(old2) == 1
t = t.replace(old2, new2)
old3 = '''"loaded": e["key"] is not None and e["key"] == self.gf_key, "fs": d["fs"],'''
new3 = '''"loaded": e["key"] is not None and e["key"] == key, "fs": d["fs"],'''
assert t.count(old3) == 1
t = t.replace(old3, new3)
p.write_bytes(t.encode("utf-8"))
print("ok", t.count("\r\n"), t.count("\n"))
