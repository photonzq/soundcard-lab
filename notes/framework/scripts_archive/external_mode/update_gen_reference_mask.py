"""The generator check's trace kept valid once a zero FRA mask is a setting (framework_plan.md, Section 176.11).

gateway/checks/data/gen_messages.json replays the messages of gen_reference.py (scripts_archive/gateway_port/
reference_tools), recorded from the earlier Python gateway, in which {"type": "fra_outputs", "mask": 0} was ignored;
the gateway now keeps a mask of 0 (no output ticked, the FRA's external mode), so every later recorded state would
differ. A fra_outputs message without a mask changes nothing in either gateway, so step 28 sends that instead, and
every recorded state stays as recorded. The tool's message list is changed alike, with a comment. Run from the
repository's root; the files keep their own line endings and the JSON its layout."""
from pathlib import Path


def edit(path, old, new):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    n = t.count(old)
    assert n == 1, (path, n)
    t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print("edited", path)


data = Path("gateway/checks/data/gen_messages.json").read_text(encoding="utf-8")
for form in ('{"msg": {"type": "fra_outputs", "mask": 0}}', '{"msg":{"type":"fra_outputs","mask":0}}'):
    if data.count(form) == 1:
        edit("gateway/checks/data/gen_messages.json", form, form.replace(', "mask": 0', "").replace(',"mask":0', ""))
        break
else:
    raise SystemExit("the step's message was not found once in gen_messages.json")
edit("notes/framework/scripts_archive/gateway_port/reference_tools/gen_reference.py",
     '    {"msg": {"type": "fra_outputs", "mask": 0}},\n',
     '    # no mask: ignored by the gateway; a mask of 0 was ignored as well until it became the FRA\'s external mode\n'
     '    # (framework_plan.md, Section 176.11), and this step then took this form, its recorded state unchanged\n'
     '    {"msg": {"type": "fra_outputs"}},\n')
