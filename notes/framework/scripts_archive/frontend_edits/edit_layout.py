import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''MAGIC_COMMAND = b"SCMCMD01"''', '''MAGIC_COMMAND = b"SCMCMD01"
MAGIC_RESULTS = b"SCMRES01"''')
rep('''COMMAND_VERSION = 1''', '''COMMAND_VERSION = 1
RESULTS_VERSION = 2  # the results mapping (kResultsLayoutVersion)
MAX_RESULT_SLOTS = 8
RESULTS_HEADER_BYTES = 4096
RESULT_BUFFER_HEADER_BYTES = 256''')
rep('''CMD_PING, CMD_TONE_SET, CMD_TONE_OFF, CMD_SHUTDOWN = 1, 20, 21, 99''',
    '''CMD_PING, CMD_TONE_SET, CMD_TONE_OFF, CMD_SHUTDOWN = 1, 20, 21, 99
# The live oscilloscope and spectrum (interfaces.md, Section 11.3) and the generator's sources (Sections 5 and 12).
CMD_SCOPE_SET, CMD_SCOPE_ARM, CMD_SCOPE_OFF = 30, 31, 32
CMD_SPECTRUM_SET, CMD_SPECTRUM_CLEAR, CMD_DELTA_SET, CMD_SPECTRUM_OFF = 33, 34, 35, 36
CMD_SPECTRUM_CROSS, CMD_SPECTRUM_HOLD = 37, 38
CMD_SOURCE_SET, CMD_SOURCE_OFF, CMD_SOURCE_BURST, CMD_SOURCE_STATUS = 40, 41, 42, 43

# The results mapping (engine/src/results_layout.h; interfaces.md, Section 10).
RESULT_SLOT_INFO = _struct([
    ("kind", "<u4", 0), ("stream_slot", "<u4", 4), ("offset", "<u8", 8), ("buffer_bytes", "<u8", 16),
    ("max_channels", "<u4", 24), ("max_points", "<u4", 28), ("name", "S24", 32)], 64)
RESULTS_HEADER = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("slot_count", "<u4", 12), ("total_bytes", "<u8", 16),
    ("engine_pid", "<u4", 24), ("slots", (RESULT_SLOT_INFO, (MAX_RESULT_SLOTS,)), 64)], 576)
SLOT_PUBLISHED = 0  # in the slot's 64-byte control block
RESULT_BUFFER = _struct([
    ("seq", "<u8", 0), ("number", "<u8", 8), ("kind", "<u4", 16), ("channels", "<u4", 20), ("points", "<u4", 24),
    ("flags", "<u4", 28), ("first_index", "<u8", 32), ("end_index", "<u8", 40), ("trigger_time", "<f8", 48),
    ("x0", "<f8", 56), ("dx", "<f8", 64), ("sample_rate", "<f8", 72), ("segments", "<u8", 80), ("window", "<u4", 88),
    ("average", "<u4", 92), ("average_count", "<u4", 96), ("scaling", "<u4", 100), ("enbw_bins", "<f8", 104),
    ("nfft", "<u4", 112), ("trigger_channel", "<u4", 116), ("trace_frames", "<u8", 120), ("cross_form", "<u4", 128),
    ("cross_a", "<u4", 132), ("cross_b", "<u4", 136), ("hop", "<u4", 140), ("equivalent_segments", "<f8", 144)], 256)
RESULT_SEQ = 0
RES_SCOPE, RES_SPECTRUM, RES_RESPONSE = 1, 2, 3
RESF_MINMAX, RESF_TRIGGERED, RESF_BREAK, RESF_COMPLETE = 1 << 0, 1 << 1, 1 << 2, 1 << 3
RESF_STOPPED, RESF_CROSS, RESF_HELD = 1 << 4, 1 << 5, 1 << 6
WINDOW_CODES = {"rect": 0, "hann": 1, "blackmanharris": 2, "flattop": 3, "blackmanharris7": 4}
AVERAGE_CODES = {"linear": 0, "exponential": 1, "peak": 2, "none": 3}
CROSS_CODES = {"off": 0, "magnitude": 1, "real": 2}
TRIGGER_TYPES = {"edge": 0, "window": 1, "pulse": 2, "generator": 3}
TRIGGER_SLOPES = {"rising": 0, "falling": 1, "either": 2}
TRIGGER_MODES = {"auto": 0, "normal": 1, "single": 2, "free": 3}
PULSE_CONDITIONS = {"shorter": 0, "longer": 1, "inside": 2, "outside": 3}
# Code 40: the kind of source (+ 256 x the sub-kind).
SOURCE_KINDS = {"white": 3, "pink": 4, "wave": 5, "dc": 6, "sweep": 7, "periodic": 8, "multitone": 9, "mls": 10}''')
rep('''    "ClientSlot": CLIENT_SLOT, "CommandRecord": COMMAND_RECORD,
}''', '''    "ClientSlot": CLIENT_SLOT, "CommandRecord": COMMAND_RECORD, "ResultsHeader": RESULTS_HEADER,
    "ResultSlotInfo": RESULT_SLOT_INFO, "ResultBuffer": RESULT_BUFFER,
}''')
rep('''    ("CommandRecord", "seq"): RECORD_SEQ, ("CommandRecord", "status"): RECORD_STATUS,
}''', '''    ("CommandRecord", "seq"): RECORD_SEQ, ("CommandRecord", "status"): RECORD_STATUS,
    ("ResultSlotControl", "published"): SLOT_PUBLISHED,
}''')
rep('''SIZES = {"StateRecord": 5136, "RingCounts": 128}''', '''SIZES = {"StateRecord": 5136, "RingCounts": 128, "ResultSlotControl": 64}''')
rep('''             "command_version": COMMAND_VERSION, "max_streams": MAX_STREAMS, "sample_type_float32": SAMPLE_TYPE_FLOAT32}''',
    '''             "command_version": COMMAND_VERSION, "max_streams": MAX_STREAMS, "sample_type_float32": SAMPLE_TYPE_FLOAT32,
             "results_version": RESULTS_VERSION, "max_result_slots": MAX_RESULT_SLOTS,
             "results_header_bytes": RESULTS_HEADER_BYTES, "result_buffer_header_bytes": RESULT_BUFFER_HEADER_BYTES}''')
p.write_text(s, encoding="utf-8")
print("layout.py extended")
