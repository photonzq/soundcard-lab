"""Maintains gateway/checks/data/gen_messages.json after the tone, the three extra tones and sources 1 to 6 started on
outputs 1 and 2 (mask 3) instead of every output (mask 0) (framework_plan.md, Section 67; edit_channel_default.py).
The reference came from the retired Python gateway, so it is not made again: the script walks the steps in order and
moves to 3 every mask of 0 that came from the default, keeping the masks a step's message set to 0 on purpose:

  - in each step's state fields `tone`, `tones` and `sources` (sources 1 to 6; 7 and 8 keep their own defaults);
  - in each step's engine commands, by their target: a tone's code 20 (target 0 the tone, 1 to 3 the extra tones;
    iargs[0], the mask) and a source's code 40 (target the slot; iargs[1]), where the reference's mask is 0 and the
    target's mask in the step's state is now 3.

A message sets an object's mask on purpose when it carries `channels` and the step's state then shows that value. The
script prints what it changed per kind; gen_check then shows whether the reference and the gateway agree. Maintained,
not frozen. Argument: the repository root.

    python regen_gen_messages_outputs.py <repository root>"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
REF = ROOT / "gateway" / "checks" / "data" / "gen_messages.json"
NEW = 3  # outputs 1 and 2, as state_defaults.inc
DEFAULT_SOURCES = 6  # sources 1 to 6 had mask 0; 7 and 8 have 1 and 2


def object_of(msg):
    """The object a message addresses: ("tone", None), ("tones", k) or ("sources", k); None otherwise."""
    if not isinstance(msg, dict):
        return None
    if msg.get("type") == "tone":
        idx = msg.get("index", 0)
        if idx in (None, 0):
            return ("tone", None)
        if isinstance(idx, int) and 1 <= idx <= 3:  # the extra tones, "tone 2" to "tone 4"
            return ("tones", idx - 1)
        return None
    if msg.get("type") == "source" and isinstance(msg.get("slot"), int):
        return ("sources", msg["slot"])
    return None


def record(fields, obj):
    kind, k = obj
    if kind == "tone":
        return fields.get("tone")
    lst = fields.get(kind)
    return lst[k] if isinstance(lst, list) and k is not None and k < len(lst) else None


def main():
    raw = REF.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    data = json.loads(text)
    same = json.dumps(data, indent=1, ensure_ascii=False) + "\n" == text
    compact = json.dumps(data, ensure_ascii=False) == text.rstrip("\n")
    explicit_zero = set()  # objects a message set to mask 0 on purpose
    changed = Counter()
    for st in data["steps"]:
        msg = st.get("step", {}).get("msg")
        obj = object_of(msg)
        fields = st.get("fields", {})
        if obj is not None and "channels" in msg:
            rec = record(fields, obj)
            if rec is not None and rec.get("channels") == msg["channels"]:  # accepted
                if msg["channels"] == 0:
                    explicit_zero.add(obj)
                else:
                    explicit_zero.discard(obj)
        targets = [("tone", None)] + [("tones", k) for k in range(3)] + [("sources", k) for k in range(DEFAULT_SOURCES)]
        for o in targets:
            rec = record(fields, o)
            if rec is not None and rec.get("channels") == 0 and o not in explicit_zero:
                rec["channels"] = NEW
                changed[f"field {o[0]}"] += 1
        for c in st.get("commands", []):
            code, target, iargs = c[0], c[1], c[3]
            if code == 20:
                tgt, pos = (("tone", None) if target == 0 else ("tones", target - 1)), 0
            elif code == 40:
                tgt, pos = ("sources", target), 1
            else:
                continue
            rec = record(fields, tgt)
            if len(iargs) > pos and iargs[pos] == 0 and rec is not None and rec.get("channels") == NEW:
                iargs[pos] = NEW
                changed[f"command {code}"] += 1
    for k, v in sorted(changed.items()):
        print(f"{k}: {v} masks 0 -> 3")
    out = (json.dumps(data, indent=1, ensure_ascii=False) + "\n") if same else (
        json.dumps(data, ensure_ascii=False) + ("\n" if text.endswith("\n") else "")) if compact else None
    if out is None:
        raise SystemExit("the reference is in neither the indented nor the compact json form; stop rather than reformat it")
    REF.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
    print("gen_messages.json written")


if __name__ == "__main__":
    main()
