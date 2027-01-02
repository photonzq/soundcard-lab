"""NumPy mirrors of the structures in shared memory (engine/src/shm_layout.h, events.h, ring.h, block_log.h,
engine_dir.h, command_ring.h). Every offset is explicit; frontend/checks/layout_check.py compares them with the sizes
and offsets that the layout_dump diagnostic prints from the compiled headers."""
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
MAGIC_RESULTS = b"SCMRES01"
LAYOUT_VERSION = 7  # control and stream mappings (kLayoutVersion)
DIRECTORY_VERSION = 1
COMMAND_VERSION = 3  # the command mapping (kCommandLayoutVersion); 3 widened the reply to 64 bytes, the record to 320
RESULTS_VERSION = 18  # the results mapping (kResultsLayoutVersion); 3 added slot 8, harmonics, and 48 meter columns;
# 4 gave the FRA slot an eleventh row (the SNR) and the impulse slot a second channel (the noise impulse), plan Section 45
# 5 added slot 9, the scope's triggered average at full rate, after the others, plan Section 52
# 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), plan Section 57
# 7 added slot 10, the X-Y picture (kind 11), after the others, plan Section 76.7
# 8 added PersistResultInfo's frames_held, the frames an X-Y picture holds, plan Section 76.9
# 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81
# 10 gives each step of a stepped sine its own dwell: FraResultInfo's dwell_s the shortest, dwell_max_s the longest,
# plan Section 90
# 11 added slot 11, the recording trigger (kind 12, 64-bit values), after the others, recording.md Section 7
# 12 added slot 12, the zoom spectrum (kind 13, its values laid out flat), after the others, plan Section 99
# 13 gave the FRA slot two rows more (13): the drive of each point and the automatic level's mark, plan Section 143.7
# 14 added slot 13, the correlation page's averager (kind 14, its values laid out flat), after the others, plan
# Section 145
# 15 lets a scope result hold frames beyond each end of its span (flag RESF_MARGIN, bit 11) and gives a meters row the
# peak method in column 36 and an inter-sample over in its flags' bit 3, plan Section 155.11
# 16 gives the impulse result's info the band the excitation played (two floats after level_rms) and the impulse slot
# a third channel, the unity path's impulse (flag RESF_UNITY, bit 12), fra_impulse_review.md finding 1
# 17 gave the FRA slot two rows more (15): H_r's gain and phase, the ratio of the two inputs' whole-window fits, plan
# Section 175.7
# 18 added slot 14, the FRA's external mode (kind 15, seven rows per bin of its band), after the others, plan Sections
# 176.9 and 176.10
MAX_RESULT_SLOTS = 15
RESULTS_HEADER_BYTES = 4096
RESULT_BUFFER_HEADER_BYTES = 256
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
    ("buffer_asked_us", "<u4", 44), ("period_100ns", "<u8", 48), ("packets", "<u8", 56), ("gap_events", "<u8", 64), ("gap_frames", "<u8", 72),
    ("refused_packets", "<u8", 80), ("discontinuities", "<u8", 88), ("timestamp_errors", "<u8", 96),
    ("silent_packets", "<u8", 104), ("repeated_packets", "<u8", 112), ("position_corrections", "<u8", 120),
    ("largest_correction", "<u8", 128), ("clipped_samples", "<u8", 136), ("time_mismatches", "<u8", 144),
    ("write_count", "<u8", 152), ("measured_rate_hz", "<f8", 160), ("device_id", "S256", 168),
    ("device_name", "S128", 424), ("stream_mapping", "S64", 552), ("raw_supported", "<u4", 616),
    ("raw_active", "<u4", 620), ("effects_known", "<u4", 624), ("effects_on", "<u4", 628), ("effects_fixed", "<u4", 632),
    ("effects_switched_off", "<u4", 636), ("sysfx_value", "<i4", 640), ("sysfx_changed", "<u4", 644),
    ("processing_mode", "<u4", 648), ("volume_known", "<u4", 656), ("volume_mute", "<u4", 660),
    ("volume_hardware", "<u4", 664), ("volume_changes", "<u4", 668), ("volume_db", "<f8", 672),
    ("volume_scalar", "<f8", 680)], 688)  # version 6: Windows' volume settings (interfaces.md Section 22.1)

STATE_FIELDS = _struct([
    ("stream_count", "<u4", 0), ("last_error", "<i4", 4), ("last_error_text", "S128", 8),
    ("results_mapping", "S64", 136), ("streams", (STREAM_STATUS, (MAX_STREAMS,)), 200),
    ("devices_mapping", "S64", 5704),
    ("input_controls_mapping", "S64", 5768)], 5832)
STATE_RECORD_SEQ = 0
STATE_RECORD_FIELDS = 8

# The device list mapping (engine/src/device_list.h; interfaces.md, Section 17.6).
MAGIC_DEVICES = b"SCMDEV01"
DEVICES_VERSION = 2  # version 2 adds the backend and an ASIO driver's buffer sizes (framework_plan.md, Section 110.19)
# start_choice, start_interface and start_rate (framework_plan.md, Section 185) in the words that were reserved
DEVICE_LIST_HEADER = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("capacity", "<u4", 12), ("count", "<u4", 24),
    ("start_choice", "<u4", 28), ("refreshes", "<u8", 32), ("start_interface", "<u4", 40),
    ("start_rate", "<u4", 44)], 64)
DEVICE_LIST_SEQ = 16
DEVICE_LIST_COUNT = 24  # the sequence count covers everything from here to the end of the records
DEVICE_RECORD = _struct([
    ("direction", "<u4", 0), ("is_default", "<u4", 4), ("mix_rate", "<u4", 8), ("mix_channels", "<u4", 12),
    ("mix_format", "<u4", 16), ("exclusive_formats", "<u4", 20), ("in_use", "<u4", 24), ("exclusive_rates", "<u4", 28),
    ("id", "S256", 32), ("name", "S128", 288), ("backend", "<u4", 416), ("asio_min_size", "<i4", 420),
    ("asio_max_size", "<i4", 424), ("asio_preferred_size", "<i4", 428), ("asio_granularity", "<i4", 432),
    ("format_bits", "<u4", 436), ("max_channels", "<u4", 440), ("interface_id", "<u4", 444)], 448)
# DEVICE_RECORD["backend"]: the system's audio interface (WASAPI, ALSA) or an ASIO driver (device_list.h, DeviceBackend).
DEVICE_BACKENDS = {0: "system", 1: "asio"}
# The rates of DEVICE_RECORD["exclusive_rates"], bit k for DEVICE_RATES[k] (engine/src/device_list.h, kDeviceRates).
DEVICE_RATES = (44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000)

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
BLK_FILTER_BREAK = 1 << 9  # filtered stream only: the input filter changed or settled (interfaces.md, Section 20.2)
BREAK_FLAGS = BLK_DISCONTINUITY | BLK_GAP | BLK_SESSION_START | BLK_SILENT | BLK_FILTER_BREAK

ENGINE_DIRECTORY = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("engine_pid", "<u4", 12),
    ("engine_start_utc_100ns", "<u8", 16), ("sequence", "<u8", 24), ("control_mapping", "S96", 32),
    ("command_mapping", "S96", 128)], 224)
DIRECTORY_SEQUENCE = 24

COMMAND_HEADER = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("record_capacity", "<u4", 12), ("client_capacity", "<u4", 16),
    ("total_bytes", "<u8", 24), ("clients_offset", "<u8", 32), ("records_offset", "<u8", 40)], 192)
COMMAND_STOP_REQUESTED = 48
COMMAND_STOP_RESUMED = 56
COMMAND_RESERVED_COUNT = 64
COMMAND_DONE_COUNT = 128
CLIENT_SLOT = _struct([("in_use", "<u4", 0), ("pid", "<u4", 4), ("heartbeat", "<u8", 8), ("name", "S48", 16)], 64)
CLIENT_IN_USE = 0
CLIENT_HEARTBEAT = 8
COMMAND_RECORD = _struct([
    ("seq", "<u8", 0), ("status", "<u4", 8), ("client", "<u4", 12), ("code", "<u4", 16), ("target", "<u4", 20),
    ("result_code", "<i4", 24), ("args", ("<f8", (8,)), 32), ("iargs", ("<i8", (4,)), 96),
    ("results", ("<f8", (4,)), 128), ("text", "S64", 160), ("reply", "S64", 224), ("spare", "S32", 288)], 320)
RECORD_SEQ = 0
RECORD_STATUS = 8

CMD_PING, CMD_TONE_SET, CMD_TONE_OFF, CMD_SHUTDOWN = 1, 20, 21, 99
# the streams' health counters back to zero: iargs[0] bit 0 input, bit 1 output (interfaces.md, Section 8)
CMD_COUNTERS_RESET = 66
# The live oscilloscope and spectrum (interfaces.md, Section 11.3) and the generator's sources (Sections 5 and 12).
CMD_SCOPE_SET, CMD_SCOPE_ARM, CMD_SCOPE_OFF = 30, 31, 32
CMD_SPECTRUM_SET, CMD_SPECTRUM_CLEAR, CMD_DELTA_SET, CMD_SPECTRUM_OFF = 33, 34, 35, 36
CMD_SPECTRUM_CROSS, CMD_SPECTRUM_HOLD = 37, 38
# The scope's persistence (interfaces.md, Section 24): code 39, the result kind of slot "persist" (bytes, width x
# height per channel), its flags and its metadata at byte 152 of the buffer header (PersistResultInfo, results_layout.h).
CMD_PERSIST_SET = 39
RES_PERSIST = 8
PERSIST_ON, PERSIST_PER_SAMPLE, PERSIST_SECONDS = 1 << 0, 1 << 1, 1 << 2
PERSIST_MIN_SIZE, PERSIST_MAX_WIDTH, PERSIST_MAX_HEIGHT, PERSIST_MAX_CHANNELS = 16, 1600, 800, 8
PERSIST_INFO_OFFSET = 152
PERSIST_INFO = _struct([
    ("width", "<u4", 0), ("height", "<u4", 4), ("flags", "<u4", 8), ("generation", "<u4", 12), ("records", "<u8", 16),
    ("skipped", "<u8", 24), ("length", "<f8", 32), ("fade", "<f8", 40), ("tag", "<f8", 48), ("dropped", "<u8", 56),
    ("first_row", "<u4", 64), ("end_row", "<u4", 68), ("frames_held", "<u8", 72)], 80)
CMD_SOURCE_SET, CMD_SOURCE_OFF, CMD_SOURCE_BURST, CMD_SOURCE_STATUS = 40, 41, 42, 43
# The output mask of codes 20 and 40 for every output: bits above the stream's outputs are cut, so the full mask is
# every output whatever the device; 0 is no output (interfaces.md, Section 5; framework_plan.md, Section 119).
EVERY_OUTPUT = 0xFFFFFFFF

# The results mapping (engine/src/results_layout.h; interfaces.md, Section 10).
RESULT_SLOT_INFO = _struct([
    ("kind", "<u4", 0), ("stream_slot", "<u4", 4), ("offset", "<u8", 8), ("buffer_bytes", "<u8", 16),
    ("max_channels", "<u4", 24), ("max_points", "<u4", 28), ("name", "S24", 32)], 64)
RESULTS_HEADER = _struct([
    ("magic", "S8", 0), ("layout_version", "<u4", 8), ("slot_count", "<u4", 12), ("total_bytes", "<u8", 16),
    ("engine_pid", "<u4", 24), ("slots", (RESULT_SLOT_INFO, (MAX_RESULT_SLOTS,)), 64)], 64 + 64 * MAX_RESULT_SLOTS)
SLOT_PUBLISHED = 0  # in the slot's 64-byte control block
RESULT_BUFFER = _struct([
    ("seq", "<u8", 0), ("number", "<u8", 8), ("kind", "<u4", 16), ("channels", "<u4", 20), ("points", "<u4", 24),
    ("flags", "<u4", 28), ("first_index", "<u8", 32), ("end_index", "<u8", 40), ("trigger_time", "<f8", 48),
    ("x0", "<f8", 56), ("dx", "<f8", 64), ("sample_rate", "<f8", 72), ("segments", "<u8", 80), ("window", "<u4", 88),
    ("average", "<u4", 92), ("average_count", "<u4", 96), ("scaling", "<u4", 100), ("enbw_bins", "<f8", 104),
    ("nfft", "<u4", 112), ("trigger_channel", "<u4", 116), ("trace_frames", "<u8", 120), ("cross_form", "<u4", 128),
    ("cross_a", "<u4", 132), ("cross_b", "<u4", 136), ("hop", "<u4", 140), ("equivalent_segments", "<f8", 144)], 256)
# A spectrum result's own info at byte 152 of its buffer header (SpectrumResultInfo; framework_plan.md, Section 51).
SPECTRUM_INFO_OFFSET = 152
SPECTRUM_INFO = _struct([("rejected_segments", "<u8", 0)], 8)
# The scope's triggered average (plan Section 52): ScopeResultInfo at byte 152 of the scope's results (slot 0) and of
# slot 9, `scope_average` (kind 10, the average at full rate); flag RESF_AVERAGED on a scope result that holds it;
# command 48 sets it (iargs[0] action 0 set, 1 stop, 2 continue, 3 start again; [1] mode 0 off, 1 linear, 2
# exponential; [2] count). Bit 18 of code 33's iargs[2] asks for the spectrum's vector average.
SCOPE_INFO_OFFSET = 152
SCOPE_INFO = _struct([("records", "<u8", 0), ("skipped", "<u8", 8), ("generation", "<u8", 16), ("mode", "<u4", 24),
                      ("count", "<u4", 28), ("held", "<u4", 32), ("complete", "<u4", 36)], 40)
RES_SCOPE_AVG, SCOPE_AVG_SLOT = 10, 9
# The X-Y picture (plan Section 76.7; interfaces.md, Section 33.5): slot 10, `xy_persist`, kind 11, one picture of
# bytes as a persistence picture's channel, PERSIST_INFO at byte 152; command 49 sets it.
RES_XY_PERSIST, XY_PERSIST_SLOT = 11, 10
# The zoom spectrum (plan Section 99; interfaces.md, Section 40): slot 12, `zoom`, kind 13, its 32-bit values laid out
# flat (the average's lines, the record in progress's, the rows, each row's last record as two uint32), ZOOM_INFO at
# byte 152; codes 85 (set), 86 (off) and 87 (the average: 0 Clear, 1 Stop, 2 Continue).
RES_ZOOM, ZOOM_SLOT, ZOOM_VALUES = 13, 12, 1 << 19
CMD_ZOOM_SET, CMD_ZOOM_OFF, CMD_ZOOM_AVERAGE = 85, 86, 87
ZOOM_INFO_OFFSET = 152
ZOOM_INFO = _struct([
    ("generation", "<u8", 0), ("epoch", "<u8", 8), ("first_out", "<u8", 16), ("lost", "<u8", 24),
    ("centre_hz", "<f8", 32), ("tag", "<f8", 40), ("progress_enbw_hz", "<f8", 48), ("state", "<u4", 56),
    ("demod", "<u4", 60), ("stages", "<u4", 64), ("lines", "<u4", 68), ("progress", "<u4", 72), ("rows", "<u4", 76),
    ("records_per_row", "<u4", 80), ("flags", "<u4", 84), ("tau", "<u8", 88)], 96)
# The correlation page's averager (plan Section 145; interfaces.md, Section 41): slot 13, `correlation`, kind 14, its
# 32-bit values laid out flat (rows of lags, then one uint32 entry per row), CORR_INFO at byte 152; codes 23 (set the
# staged entries), 24 (stage up to eight entries), 25 (off) and 26 (the average: 0 Clear, 1 Stop, 2 Continue).
RES_CORRELATION, CORR_SLOT, CORR_VALUES = 14, 13, 1 << 22
CMD_CORR_SET, CMD_CORR_ENTRIES, CMD_CORR_OFF, CMD_CORR_AVERAGE = 23, 24, 25, 26
CORR_INFO_OFFSET = 152
CORR_INFO = _struct([
    ("generation", "<u8", 0), ("rejected", "<u8", 8), ("output_lost", "<u8", 16), ("offset_frames", "<f8", 24),
    ("tag", "<f8", 32), ("rows", "<u4", 40), ("lags", "<u4", 44), ("center", "<u4", 48), ("estimator", "<u4", 52),
    ("state", "<u4", 56), ("offset_source", "<u4", 60), ("max_entries", "<u4", 64), ("reserved", "<u4", 68)], 72)
# The FRA's external mode (plan Sections 176.9 and 176.10; interfaces.md, Section 13.14): slot 14, `xresponse`, kind
# 15, seven float32 rows per bin of the band (frequency, H1 dB and degrees, H2 dB and degrees, coherence, SNR dB),
# XRESPONSE_INFO at byte 152 (results_layout.h, XResponseResultInfo, where each field is explained): segments and
# rejected, what went into the average and what was left out; breaks and missed, what the free run's reader met;
# equivalent, the average's worth in independent segments (Eq. 578); delay_frames, the lag of the response taken out
# running free; tau_w_s, per hit, the time constant in seconds of the exponential window on the response, whose added
# decay rate 1 / tau_w a curve fit takes out (Eq. 577); mode 1 running free, 2 a record per hit.
RES_XRESPONSE, XRESPONSE_SLOT, XRESPONSE_ROWS, XRESPONSE_BINS = 15, 14, 7, (1 << 17) + 1
XRESPONSE_INFO_OFFSET = 152
XRESPONSE_INFO = _struct([
    ("run_id", "<u8", 0), ("segments", "<u8", 8), ("rejected", "<u8", 16), ("breaks", "<u8", 24),
    ("missed", "<u8", 32), ("equivalent", "<f8", 40), ("delay_frames", "<f8", 48), ("tau_w_s", "<f8", 56),
    ("nfft", "<u4", 64), ("hop", "<u4", 68), ("mode", "<u4", 72), ("response_channel", "<u4", 76),
    ("reference_channel", "<i4", 80), ("first_bin", "<u4", 84), ("hits", "<u4", 88), ("low_hz", "<f4", 92),
    ("high_hz", "<f4", 96), ("reserved", "<u4", 100)], 104)
CMD_XY_PERSIST_SET = 49
PERSIST_XY = 1 << 3
RESF_AVERAGED = 1 << 9
RESF_CROSS_INVERTED = 1 << 10  # spectrum: channel b of the cross pair taken with the opposite sign (plan Section 85.6)
# scope: the values hold (points - trace_frames) / 2 frames before and after the span, whose first_index, end_index and
# x0 they keep, so that value m + i is the span's frame i (layout version 15; plan Section 155.11)
RESF_MARGIN = 1 << 11
# impulse: the last channel is the unity path's impulse (layout version 16; fra_impulse_review.md, finding 1)
RESF_UNITY = 1 << 12
CMD_SCOPE_AVERAGE = 48
SPECTRUM_VECTOR_BIT = 1 << 18
RESULT_SEQ = 0
RES_SCOPE, RES_SPECTRUM, RES_RESPONSE = 1, 2, 3
RESF_MINMAX, RESF_TRIGGERED, RESF_BREAK, RESF_COMPLETE = 1 << 0, 1 << 1, 1 << 2, 1 << 3
RESF_STOPPED, RESF_CROSS, RESF_HELD = 1 << 4, 1 << 5, 1 << 6
RESF_FILTERED = 1 << 7  # computed from the filtered input (interfaces.md, Section 20.4)
RESF_PARTIAL = 1 << 8  # FRA, impulse: the result so far of a run measuring, cancelled or failed (Section 13.2)
# The input filter (interfaces.md, Section 20): codes, the result kind of slot "filter" and its columns.
CMD_FILTER_LOAD, CMD_FILTER_APPLY, CMD_FILTER_OFF = 90, 91, 92
# The filter on each generator source (interfaces.md, Section 25.3): target the filter slot, 0 to 12.
CMD_GEN_FILTER_LOAD, CMD_GEN_FILTER_TAPS, CMD_GEN_FILTER_APPLY, CMD_GEN_FILTER_OFF = 93, 94, 95, 96
# The engine's harmonic demodulator (interfaces.md, Sections 26.2 and 26.6): code 97 and slot "harmonics" (slot 8,
# kind 9, 64-bit values, HarmonicsResultInfo at byte 152 of the buffer header); code 82 and the meters' row of 48.
CMD_HARMONICS_MEASURE = 97
CMD_METERS_HARMONICS = 82
RES_HARMONICS = 9
HARMONICS_SLOT, HARMONICS_COLUMNS = 8, 25
METER_COLUMNS = 48
HARMONICS_INFO_OFFSET = 152
HARMONICS_INFO = _struct([
    ("request", "<u8", 0), ("first_index", "<u8", 8), ("frames", "<u8", 16), ("window", "<u4", 24), ("input", "<u4", 28),
    ("reference", "<i4", 32), ("mask", "<u4", 36), ("harmonics", "<u4", 40), ("frequency", "<f8", 48),
    ("delta", "<f8", 56)], 64)
RES_FILTER = 7
FILTER_COLUMNS = 89
FC_FLAGS, FC_SECTIONS, FC_TAPS, FC_SIGMA, FC_START, FC_SETTLED, FC_GENERATION, FC_SETTLE_S, FC_PARALLEL, FC_SOS = \
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9
FRA_FILTERED_BIT = 1 << 16  # code 70/73, iargs[1]: measure on the filtered input
WINDOW_CODES = {"rect": 0, "hann": 1, "blackmanharris": 2, "flattop": 3, "blackmanharris7": 4, "hft90d": 5,
                "hft116d": 6, "hft144d": 7, "albrecht7": 8}
AVERAGE_CODES = {"linear": 0, "exponential": 1, "peak": 2, "none": 3}
CROSS_CODES = {"off": 0, "magnitude": 1, "real": 2}
TRIGGER_TYPES = {"edge": 0, "window": 1, "pulse": 2, "generator": 3}
TRIGGER_SLOPES = {"rising": 0, "falling": 1, "either": 2}
TRIGGER_MODES = {"auto": 0, "normal": 1, "single": 2, "free": 3}
PULSE_CONDITIONS = {"shorter": 0, "longer": 1, "inside": 2, "outside": 3}
# Code 40: the kind of source (+ 256 x the sub-kind).
SOURCE_KINDS = {"white": 3, "pink": 4, "wave": 5, "dc": 6, "sweep": 7, "periodic": 8, "multitone": 9, "mls": 10,
                "pass": 11, "control": 12}
# The pass-through (interfaces.md, Section 23): its settings and its status.
CMD_PASS_SET, CMD_PASS_STATUS = 44, 45
PASS_STATES = {0: "off", 1: "measuring", 2: "playing", 3: "refused", 4: "no input", 5: "rates differ"}
CMD_INPUT_REOPEN, CMD_SYSFX_DISABLE, CMD_SYSFX_RESTORE = 60, 61, 62  # Windows' processing of the input
CMD_DEVICES_REFRESH, CMD_OUTPUT_REOPEN = 63, 64  # the devices (Section 17.6)
CMD_FRA_START, CMD_FRA_CANCEL, CMD_FRA_STATUS, CMD_FRA_SWEEP_START = 70, 71, 72, 73
CMD_RESUME = 74
# The input's controls (interfaces.md, Section 28).
CMD_INPUT_CONTROLS_REFRESH, CMD_INPUT_CONTROL_SET, CMD_INPUT_ROUTE_SET, CMD_INPUT_CHANNELS_SET = 67, 68, 69, 75
CMD_GEN_REFERENCE = 77  # a tone's or source's phase reference (interfaces.md, Section 8.10)
CHANNEL_MAPS = {"LR": 0, "LL": 1, "RR": 2, "RL": 3}
OUTPUT_SHARED, OUTPUT_EXCLUSIVE = 0, 2  # iargs[0] of CMD_OUTPUT_REOPEN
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
CS_LOST = 255  # the poll's answer when a later command took the record; never stored (race_audit.md, RACE-12)

STREAM_STATES = {0: "closed", 1: "open", 2: "running", 3: "device lost", 4: "error"}
FORMATS = {0: "unknown", 1: "int16", 2: "int24", 3: "int24-in-32", 4: "int32", 5: "float32"}
EVENT_NAMES = {1: "session start", 2: "gap", 3: "refused", 4: "discontinuity", 5: "position back", 6: "long gap",
               7: "timestamp error", 8: "device lost", 9: "stream open", 10: "stream start", 11: "stream stop",
               12: "error", 13: "mark", 14: "repeat dropped", 15: "underrun", 16: "clipped", 17: "time mismatch",
               18: "effects changed", 19: "filter change", 20: "volume changed", 21: "pass offset",
               22: "pass missing", 23: "pass drift", 24: "time rebase", 25: "zero run"}

# Structure name in layout_dump -> (dtype, {field name in layout_dump: offset in this module})
CHECKED = {
    "ControlHeader": CONTROL_HEADER, "StreamStatus": STREAM_STATUS, "StateFields": STATE_FIELDS,
    "EventRingHeader": EVENT_RING_HEADER, "EventRecord": EVENT_RECORD, "StreamHeader": STREAM_HEADER,
    "BlockRecord": BLOCK_RECORD, "EngineDirectory": ENGINE_DIRECTORY, "CommandHeader": COMMAND_HEADER,
    "ClientSlot": CLIENT_SLOT, "CommandRecord": COMMAND_RECORD, "ResultsHeader": RESULTS_HEADER,
    "ResultSlotInfo": RESULT_SLOT_INFO, "ResultBuffer": RESULT_BUFFER, "DeviceListHeader": DEVICE_LIST_HEADER,
    "DeviceRecord": DEVICE_RECORD, "PersistResultInfo": PERSIST_INFO, "HarmonicsResultInfo": HARMONICS_INFO,
    "SpectrumResultInfo": SPECTRUM_INFO,
    "ScopeResultInfo": SCOPE_INFO, "ZoomResultInfo": ZOOM_INFO, "CorrResultInfo": CORR_INFO,
    "XResponseResultInfo": XRESPONSE_INFO,
}
EXTRA_OFFSETS = {  # fields kept as offsets rather than dtype fields (atomic words read through the helper library)
    ("StateRecord", "seq"): STATE_RECORD_SEQ, ("StateRecord", "fields"): STATE_RECORD_FIELDS,
    ("ControlHeader", "heartbeat"): CONTROL_HEARTBEAT, ("EventRingHeader", "count"): EVENT_RING_COUNT,
    ("StreamHeader", "ring"): STREAM_RING, ("StreamHeader", "block_count"): STREAM_BLOCK_COUNT,
    ("RingCounts", "write_count"): RING_WRITE_COUNT, ("RingCounts", "read_count"): RING_READ_COUNT,
    ("RingCounts", "hold"): RING_HOLD, ("EngineDirectory", "sequence"): DIRECTORY_SEQUENCE,
    ("CommandHeader", "reserved_count"): COMMAND_RESERVED_COUNT, ("CommandHeader", "done_count"): COMMAND_DONE_COUNT,
    ("CommandHeader", "stop_requested"): COMMAND_STOP_REQUESTED, ("CommandHeader", "stop_resumed"): COMMAND_STOP_RESUMED,
    ("ClientSlot", "in_use"): CLIENT_IN_USE, ("ClientSlot", "heartbeat"): CLIENT_HEARTBEAT,
    ("CommandRecord", "seq"): RECORD_SEQ, ("CommandRecord", "status"): RECORD_STATUS,
    ("ResultSlotControl", "published"): SLOT_PUBLISHED, ("DeviceListHeader", "seq"): DEVICE_LIST_SEQ,
    ("ResultBuffer", "pad"): SPECTRUM_INFO_OFFSET,  # byte 152: each kind's own info (FRA, persistence, ...)
}
SIZES = {"StateRecord": 5840, "RingCounts": 128, "ResultSlotControl": 64}
CONSTANTS = {"layout_version": LAYOUT_VERSION, "directory_version": DIRECTORY_VERSION,
             "command_version": COMMAND_VERSION, "max_streams": MAX_STREAMS, "sample_type_float32": SAMPLE_TYPE_FLOAT32,
             "results_version": RESULTS_VERSION, "max_result_slots": MAX_RESULT_SLOTS,
             "results_header_bytes": RESULTS_HEADER_BYTES, "result_buffer_header_bytes": RESULT_BUFFER_HEADER_BYTES,
             "meter_columns": METER_COLUMNS, "harmonics_slot": HARMONICS_SLOT, "harmonics_columns": HARMONICS_COLUMNS,
             "zoom_slot": ZOOM_SLOT, "zoom_values": ZOOM_VALUES, "corr_slot": CORR_SLOT, "corr_values": CORR_VALUES,
             "xresponse_slot": XRESPONSE_SLOT, "xresponse_rows": XRESPONSE_ROWS, "xresponse_bins": XRESPONSE_BINS,
             "devices_version": DEVICES_VERSION}
