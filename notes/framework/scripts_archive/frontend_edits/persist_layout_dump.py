"""layout_dump.cpp and layout.py: PersistResultInfo compared like the other structures (Section 23)."""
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


edit("notes/framework/scripts_archive/engine_diagnostics/layout_dump.cpp", [(
    """    F(ResultBuffer, hop); F(ResultBuffer, equivalent_segments);
    end();
""", """    F(ResultBuffer, hop); F(ResultBuffer, equivalent_segments);
    end();
    begin("PersistResultInfo", sizeof(PersistResultInfo));
    F(PersistResultInfo, width); F(PersistResultInfo, height); F(PersistResultInfo, flags);
    F(PersistResultInfo, generation); F(PersistResultInfo, records); F(PersistResultInfo, skipped);
    F(PersistResultInfo, length); F(PersistResultInfo, fade); F(PersistResultInfo, tag); F(PersistResultInfo, dropped);
    end();
""")])

edit("frontend/scm_client/layout.py", [(
    """    "ResultSlotInfo": RESULT_SLOT_INFO, "ResultBuffer": RESULT_BUFFER, "DeviceListHeader": DEVICE_LIST_HEADER,
    "DeviceRecord": DEVICE_RECORD,
}""", """    "ResultSlotInfo": RESULT_SLOT_INFO, "ResultBuffer": RESULT_BUFFER, "DeviceListHeader": DEVICE_LIST_HEADER,
    "DeviceRecord": DEVICE_RECORD, "PersistResultInfo": PERSIST_INFO,
}""")])
print("ok")
