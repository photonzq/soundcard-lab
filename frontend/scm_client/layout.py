"""NumPy mirrors of the structures in shared memory (engine/src/shm_layout.h, events.h, ring.h, block_log.h,
engine_dir.h, command_ring.h). Every offset is explicit; frontend/checks/layout_check.py compares them with the sizes
and offsets that engine/tools/layout_dump prints from the compiled headers."""
import numpy as np


def _struct(fields, itemsize):
    names = [f[0] for f in fields]
    formats = [f[1] for f in fields]
    offsets = [f[2] for f in fields]
    return np.dtype({"names": names, "formats": formats, "offsets": offsets, "itemsize": itemsize})


MAGIC_CONTROL = b"SCMCTL01"
MAGIC_STREAM = b"SCMSTR01"
MAGIC_DIRECTORY = b"SCMDIR01"
MAGIC_COMMAND = b"SCMCMD01"
LAYOUT_VERSION = 5  # control and stream mappings (kLayoutVersion)
DIRECTORY_VERSION = 1
COMMAND_VERSION = 1
MAX_STREAMS = 8

CONTROL_HEADER = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("engine_pid", "<u4", 12), ("total_bytes", "<u8", 16),
    ("state_offset", "<u8", 24), ("events_offset", "<u8", 32), ("engine_start_utc_100ns", "<u8", 40),
    ("heartbeat_interval_ms", "<u8", 48), ("heartbeat", "<u8", 64)], 128)
CONTROL_HEARTBEAT = 64

STREAM_STATUS = _struct([
    ("in_use", "<u4", 0), ("direction", "<u4", 4), ("stream_state", "<u4", 8), ("generation", "<u4", 12),
    ("session", "<u4", 16), ("share_mode", "<u4", 20), ("wait_mode", "<u4", 24), ("sample_rate", "<u4", 28),
    ("channels", "<u4", 32), ("device_format", "<u4", 36), ("buffer_frames", "<u4", 40),
    ("period_100ns", "<u8", 48), ("packets", "<u8", 56), ("gap_events", "<u8", 64), ("gap_frames", "<u8", 72),
    ("refused_packets", "<u8", 80), ("discontinuities", "<u8", 88), ("timestamp_errors", "<u8", 96),
    ("silent_packets", "<u8", 104), ("repeated_packets", "<u8", 112), ("position_corrections", "<u8", 120),
    ("largest_correction", "<u8", 128), ("clipped_samples", "<u8", 136), ("time_mismatches", "<u8", 144),
    ("write_count", "<u8", 152), ("measured_rate_hz", "<f8", 160), ("device_id", "S256", 168),
    ("device_name", "S128", 424), ("stream_mapping", "S64", 552), ("raw_supported", "<u4", 616),
    ("raw_active", "<u4", 620), ("effects_known", "<u4", 624), ("effects_on", "<u4", 628), ("effects_fixed", "<u4", 632),
    ("effects_switched_off", "<u4", 636), ("sysfx_value", "<i4", 640), ("sysfx_changed", "<u4", 644),
    ("processing_mode", "<u4", 648)], 656)

STATE_FIELDS = _struct([
    ("stream_count", "<u4", 0), ("last_error", "<i4", 4), ("last_error_text", "S128", 8),
    ("results_mapping", "S64", 136), ("streams", (STREAM_STATUS, (MAX_STREAMS,)), 200)], 5448)
STATE_RECORD_SEQ = 0
STATE_RECORD_FIELDS = 8

EVENT_RING_HEADER = _struct([("capacity", "<u8", 0), ("mask", "<u8", 8), ("count", "<u8", 64)], 128)
EVENT_RING_COUNT = 64
EVENT_RECORD = _struct([
    ("seq", "<u8", 0), ("index", "<u8", 8), ("qpc_100ns", "<u8", 16), ("code", "<u4", 24), ("session", "<u4", 28),
    ("arg0", "<u8", 32), ("arg1", "<u8", 40), ("stream", "<u4", 48), ("text", "S12", 52)], 64)

STREAM_HEADER = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("generation", "<u4", 12), ("total_bytes", "<u8", 16),
    ("sample_rate", "<u4", 24), ("channels", "<u4", 28), ("sample_type", "<u4", 32), ("bytes_per_sample", "<u4", 36),
    ("capacity_frames", "<u8", 40), ("largest_write_frames", "<u8", 48), ("block_capacity", "<u8", 56),
    ("blocks_offset", "<u8", 64), ("samples_offset", "<u8", 72)], 320)
STREAM_RING = 128  # RingCounts inside the stream header
RING_WRITE_COUNT = 0
RING_READ_COUNT = 64
RING_HOLD = 72
STREAM_BLOCK_COUNT = 256
SAMPLE_TYPE_FLOAT32 = 1

BLOCK_RECORD = _struct([
    ("first_index", "<u8", 0), ("device_position", "<u8", 8), ("qpc_100ns", "<u8", 16), ("frames", "<u4", 24),
    ("flags", "<u4", 28)], 32)
BLK_DISCONTINUITY = 1 << 0
BLK_SILENT = 1 << 1
BLK_TIMESTAMP_ERROR = 1 << 2
BLK_GAP = 1 << 3
BLK_AFTER_REFUSAL = 1 << 4
BLK_SESSION_START = 1 << 5
BLK_POSITION_CORRECTED = 1 << 6
BLK_REPEAT_DROPPED = 1 << 7
BLK_TIME_MISMATCH = 1 << 8
BREAK_FLAGS = BLK_DISCONTINUITY | BLK_GAP | BLK_SESSION_START | BLK_SILENT

ENGINE_DIRECTORY = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("engine_pid", "<u4", 12),
    ("engine_start_utc_100ns", "<u8", 16), ("sequence", "<u8", 24), ("control_mapping", "S96", 32),
    ("command_mapping", "S96", 128)], 224)
DIRECTORY_SEQUENCE = 24

COMMAND_HEADER = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("record_capacity", "<u4", 12), ("client_capacity", "<u4", 16),
    ("total_bytes", "<u8", 24), ("clients_offset", "<u8", 32), ("records_offset", "<u8", 40)], 192)
COMMAND_RESERVED_COUNT = 64
COMMAND_DONE_COUNT = 128
CLIENT_SLOT = _struct([("in_use", "<u4", 0), ("pid", "<u4", 4), ("heartbeat", "<u8", 8), ("name", "S48", 16)], 64)
CLIENT_IN_USE = 0
CLIENT_HEARTBEAT = 8
COMMAND_RECORD = _struct([
    ("seq", "<u8", 0), ("status", "<u4", 8), ("client", "<u4", 12), ("code", "<u4", 16), ("target", "<u4", 20),
    ("result_code", "<i4", 24), ("args", ("<f8", (8,)), 32), ("iargs", ("<i8", (4,)), 96),
    ("results", ("<f8", (4,)), 128), ("text", "S64", 160), ("reply", "S32", 224)], 256)
RECORD_SEQ = 0
RECORD_STATUS = 8

CMD_PING, CMD_TONE_SET, CMD_TONE_OFF, CMD_SHUTDOWN = 1, 20, 21, 99
CMD_INPUT_REOPEN, CMD_SYSFX_DISABLE, CMD_SYSFX_RESTORE = 60, 61, 62  # Windows' processing of the input
INPUT_SHARED_RAW, INPUT_SHARED_DEFAULT, INPUT_EXCLUSIVE = 0, 1, 2  # iargs[0] of CMD_INPUT_REOPEN
# The effect bits of the stream status (EffectBit in wasapi_stream.h): bit k is the k-th AUDIO_EFFECT_TYPE of ksmedia.h.
EFFECT_NAMES = ["echo cancellation", "noise suppression", "gain control", "beamforming", "constant tone removal",
                "equalizer", "loudness equalizer", "bass boost", "virtual surround", "virtual headphones",
                "speaker fill", "room correction", "bass management", "environmental effects", "speaker protection",
                "speaker compensation", "dynamic range compression", "far-field beamforming", "deep noise suppression"]


def effect_names(bits):
    out = [n for k, n in enumerate(EFFECT_NAMES) if bits & (1 << k)]
    if bits & (1 << 31):
        out.append("another effect")
    return out


CS_PENDING, CS_DONE, CS_FAILED, CS_ABANDONED, CS_UNKNOWN = 0, 1, 2, 3, 4

STREAM_STATES = {0: "closed", 1: "open", 2: "running", 3: "device lost", 4: "error"}
FORMATS = {0: "unknown", 1: "int16", 2: "int24", 3: "int24-in-32", 4: "int32", 5: "float32"}
EVENT_NAMES = {1: "session start", 2: "gap", 3: "refused", 4: "discontinuity", 5: "position back", 6: "long gap",
               7: "timestamp error", 8: "device lost", 9: "stream open", 10: "stream start", 11: "stream stop",
               12: "error", 13: "mark", 14: "repeat dropped", 15: "underrun", 16: "clipped", 17: "time mismatch",
               18: "effects changed"}

# Structure name in layout_dump -> (dtype, {field name in layout_dump: offset in this module})
CHECKED = {
    "ControlHeader": CONTROL_HEADER, "StreamStatus": STREAM_STATUS, "StateFields": STATE_FIELDS,
    "EventRingHeader": EVENT_RING_HEADER, "EventRecord": EVENT_RECORD, "StreamHeader": STREAM_HEADER,
    "BlockRecord": BLOCK_RECORD, "EngineDirectory": ENGINE_DIRECTORY, "CommandHeader": COMMAND_HEADER,
    "ClientSlot": CLIENT_SLOT, "CommandRecord": COMMAND_RECORD,
}
EXTRA_OFFSETS = {  # fields kept as offsets rather than dtype fields (atomic words read through the helper library)
    ("StateRecord", "seq"): STATE_RECORD_SEQ, ("StateRecord", "fields"): STATE_RECORD_FIELDS,
    ("ControlHeader", "heartbeat"): CONTROL_HEARTBEAT, ("EventRingHeader", "count"): EVENT_RING_COUNT,
    ("StreamHeader", "ring"): STREAM_RING, ("StreamHeader", "block_count"): STREAM_BLOCK_COUNT,
    ("RingCounts", "write_count"): RING_WRITE_COUNT, ("RingCounts", "read_count"): RING_READ_COUNT,
    ("RingCounts", "hold"): RING_HOLD, ("EngineDirectory", "sequence"): DIRECTORY_SEQUENCE,
    ("CommandHeader", "reserved_count"): COMMAND_RESERVED_COUNT, ("CommandHeader", "done_count"): COMMAND_DONE_COUNT,
    ("ClientSlot", "in_use"): CLIENT_IN_USE, ("ClientSlot", "heartbeat"): CLIENT_HEARTBEAT,
    ("CommandRecord", "seq"): RECORD_SEQ, ("CommandRecord", "status"): RECORD_STATUS,
}
SIZES = {"StateRecord": 5456, "RingCounts": 128}
CONSTANTS = {"layout_version": LAYOUT_VERSION, "directory_version": DIRECTORY_VERSION,
             "command_version": COMMAND_VERSION, "max_streams": MAX_STREAMS, "sample_type_float32": SAMPLE_TYPE_FLOAT32}
