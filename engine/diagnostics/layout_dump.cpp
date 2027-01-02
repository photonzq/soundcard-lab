// Prints the size and the field offsets of every structure in shared memory as JSON, from the compiled headers, so
// that a client written in another language (the Python front end) can check its own definitions against them
// (frontend/checks/layout_check.py), and the layout versions and constants. Usage: layout_dump > layout.json
#include <cstddef>
#include <cstdio>

#include "block_log.h"
#include "command_ring.h"
#include "correlation.h"
#include "device_list.h"
#include "engine_dir.h"
#include "events.h"
#include "meters.h"
#include "results_layout.h"
#include "ring.h"
#include "shm_layout.h"

static bool g_first_struct = true;
static bool g_first_field = true;

static void begin(const char* name, size_t size) {
    std::printf("%s\n  \"%s\": {\"size\": %zu, \"fields\": {", g_first_struct ? "" : ",", name, size);
    g_first_struct = false;
    g_first_field = true;
}

static void field(const char* name, size_t offset) {
    std::printf("%s\"%s\": %zu", g_first_field ? "" : ", ", name, offset);
    g_first_field = false;
}

static void end() { std::printf("}}"); }

#define F(type, member) field(#member, offsetof(type, member))

int main() {
    std::printf("{");
    begin("ControlHeader", sizeof(ControlHeader));
    F(ControlHeader, magic); F(ControlHeader, layout_version); F(ControlHeader, engine_pid);
    F(ControlHeader, total_bytes); F(ControlHeader, state_offset); F(ControlHeader, events_offset);
    F(ControlHeader, engine_start_utc_100ns); F(ControlHeader, heartbeat_interval_ms); F(ControlHeader, heartbeat);
    end();
    begin("StateRecord", sizeof(StateRecord));
    F(StateRecord, seq); F(StateRecord, fields);
    end();
    begin("StateFields", sizeof(StateFields));
    F(StateFields, stream_count); F(StateFields, last_error); F(StateFields, last_error_text);
    F(StateFields, results_mapping); F(StateFields, streams); F(StateFields, devices_mapping);
    F(StateFields, input_controls_mapping);
    end();
    begin("StreamStatus", sizeof(StreamStatus));
    F(StreamStatus, in_use); F(StreamStatus, direction); F(StreamStatus, stream_state); F(StreamStatus, generation);
    F(StreamStatus, session); F(StreamStatus, share_mode); F(StreamStatus, wait_mode); F(StreamStatus, sample_rate);
    F(StreamStatus, channels); F(StreamStatus, device_format); F(StreamStatus, buffer_frames);
    F(StreamStatus, buffer_asked_us); F(StreamStatus, period_100ns); F(StreamStatus, packets); F(StreamStatus, gap_events); F(StreamStatus, gap_frames);
    F(StreamStatus, refused_packets); F(StreamStatus, discontinuities); F(StreamStatus, timestamp_errors);
    F(StreamStatus, silent_packets); F(StreamStatus, repeated_packets); F(StreamStatus, position_corrections);
    F(StreamStatus, largest_correction); F(StreamStatus, clipped_samples); F(StreamStatus, time_mismatches);
    F(StreamStatus, write_count);
    F(StreamStatus, measured_rate_hz); F(StreamStatus, device_id); F(StreamStatus, device_name);
    F(StreamStatus, stream_mapping); F(StreamStatus, raw_supported); F(StreamStatus, raw_active);
    F(StreamStatus, effects_known); F(StreamStatus, effects_on); F(StreamStatus, effects_fixed);
    F(StreamStatus, effects_switched_off); F(StreamStatus, sysfx_value); F(StreamStatus, sysfx_changed);
    F(StreamStatus, processing_mode); F(StreamStatus, volume_known); F(StreamStatus, volume_mute);
    F(StreamStatus, volume_hardware); F(StreamStatus, volume_changes); F(StreamStatus, volume_db);
    F(StreamStatus, volume_scalar);
    end();
    begin("DeviceListHeader", sizeof(DeviceListHeader));
    F(DeviceListHeader, magic); F(DeviceListHeader, layout_version); F(DeviceListHeader, capacity);
    F(DeviceListHeader, seq); F(DeviceListHeader, count); F(DeviceListHeader, refreshes);
    F(DeviceListHeader, start_choice); F(DeviceListHeader, start_interface); F(DeviceListHeader, start_rate);
    end();
    begin("DeviceRecord", sizeof(DeviceRecord));
    F(DeviceRecord, direction); F(DeviceRecord, is_default); F(DeviceRecord, mix_rate); F(DeviceRecord, mix_channels);
    F(DeviceRecord, mix_format); F(DeviceRecord, exclusive_formats); F(DeviceRecord, in_use); F(DeviceRecord, exclusive_rates); F(DeviceRecord, id);
    F(DeviceRecord, name); F(DeviceRecord, backend); F(DeviceRecord, asio_min_size); F(DeviceRecord, asio_max_size);
    F(DeviceRecord, asio_preferred_size); F(DeviceRecord, asio_granularity);
    F(DeviceRecord, format_bits); F(DeviceRecord, max_channels); F(DeviceRecord, interface_id);
    end();
    begin("EventRingHeader", sizeof(EventRingHeader));
    F(EventRingHeader, capacity); F(EventRingHeader, mask); F(EventRingHeader, count);
    end();
    begin("EventRecord", sizeof(EventRecord));
    F(EventRecord, seq); F(EventRecord, index); F(EventRecord, qpc_100ns); F(EventRecord, code); F(EventRecord, session);
    F(EventRecord, arg0); F(EventRecord, arg1); F(EventRecord, stream); F(EventRecord, text);
    end();
    begin("StreamHeader", sizeof(StreamHeader));
    F(StreamHeader, magic); F(StreamHeader, layout_version); F(StreamHeader, generation); F(StreamHeader, total_bytes);
    F(StreamHeader, sample_rate); F(StreamHeader, channels); F(StreamHeader, sample_type);
    F(StreamHeader, bytes_per_sample); F(StreamHeader, capacity_frames); F(StreamHeader, largest_write_frames);
    F(StreamHeader, block_capacity); F(StreamHeader, blocks_offset); F(StreamHeader, samples_offset);
    F(StreamHeader, ring); F(StreamHeader, block_count);
    end();
    begin("RingCounts", sizeof(RingCounts));
    F(RingCounts, write_count); F(RingCounts, read_count); F(RingCounts, hold);
    end();
    begin("BlockRecord", sizeof(BlockRecord));
    F(BlockRecord, first_index); F(BlockRecord, device_position); F(BlockRecord, qpc_100ns); F(BlockRecord, frames);
    F(BlockRecord, flags);
    end();
    begin("EngineDirectory", sizeof(EngineDirectory));
    F(EngineDirectory, magic); F(EngineDirectory, layout_version); F(EngineDirectory, engine_pid);
    F(EngineDirectory, engine_start_utc_100ns); F(EngineDirectory, sequence); F(EngineDirectory, control_mapping);
    F(EngineDirectory, command_mapping);
    end();
    begin("CommandHeader", sizeof(CommandHeader));
    F(CommandHeader, magic); F(CommandHeader, layout_version); F(CommandHeader, record_capacity);
    F(CommandHeader, client_capacity); F(CommandHeader, total_bytes); F(CommandHeader, clients_offset);
    F(CommandHeader, records_offset); F(CommandHeader, reserved_count); F(CommandHeader, done_count);
    F(CommandHeader, stop_requested); F(CommandHeader, stop_resumed);
    end();
    begin("ClientSlot", sizeof(ClientSlot));
    F(ClientSlot, in_use); F(ClientSlot, pid); F(ClientSlot, heartbeat); F(ClientSlot, name);
    end();
    begin("CommandRecord", sizeof(CommandRecord));
    F(CommandRecord, seq); F(CommandRecord, status); F(CommandRecord, client); F(CommandRecord, code);
    F(CommandRecord, target); F(CommandRecord, result_code); F(CommandRecord, args); F(CommandRecord, iargs);
    F(CommandRecord, results); F(CommandRecord, text); F(CommandRecord, reply); F(CommandRecord, spare);
    end();
    begin("ResultsHeader", sizeof(ResultsHeader));
    F(ResultsHeader, magic); F(ResultsHeader, layout_version); F(ResultsHeader, slot_count);
    F(ResultsHeader, total_bytes); F(ResultsHeader, engine_pid); F(ResultsHeader, slots);
    end();
    begin("ResultSlotInfo", sizeof(ResultSlotInfo));
    F(ResultSlotInfo, kind); F(ResultSlotInfo, stream_slot); F(ResultSlotInfo, offset); F(ResultSlotInfo, buffer_bytes);
    F(ResultSlotInfo, max_channels); F(ResultSlotInfo, max_points); F(ResultSlotInfo, name);
    end();
    begin("ResultSlotControl", sizeof(ResultSlotControl));
    F(ResultSlotControl, published);
    end();
    begin("ResultBuffer", sizeof(ResultBuffer));
    F(ResultBuffer, seq); F(ResultBuffer, number); F(ResultBuffer, kind); F(ResultBuffer, channels);
    F(ResultBuffer, points); F(ResultBuffer, flags); F(ResultBuffer, first_index); F(ResultBuffer, end_index);
    F(ResultBuffer, trigger_time); F(ResultBuffer, x0); F(ResultBuffer, dx); F(ResultBuffer, sample_rate);
    F(ResultBuffer, segments); F(ResultBuffer, window); F(ResultBuffer, average); F(ResultBuffer, average_count);
    F(ResultBuffer, scaling); F(ResultBuffer, enbw_bins); F(ResultBuffer, nfft); F(ResultBuffer, trigger_channel);
    F(ResultBuffer, trace_frames); F(ResultBuffer, cross_form); F(ResultBuffer, cross_a); F(ResultBuffer, cross_b);
    F(ResultBuffer, hop); F(ResultBuffer, equivalent_segments); F(ResultBuffer, pad);
    end();
    begin("PersistResultInfo", sizeof(PersistResultInfo));
    F(PersistResultInfo, width); F(PersistResultInfo, height); F(PersistResultInfo, flags);
    F(PersistResultInfo, generation); F(PersistResultInfo, records); F(PersistResultInfo, skipped);
    F(PersistResultInfo, length); F(PersistResultInfo, fade); F(PersistResultInfo, tag); F(PersistResultInfo, dropped);
    F(PersistResultInfo, first_row); F(PersistResultInfo, end_row); F(PersistResultInfo, frames_held);
    end();
    begin("ScopeResultInfo", sizeof(ScopeResultInfo));
    F(ScopeResultInfo, records); F(ScopeResultInfo, skipped); F(ScopeResultInfo, generation); F(ScopeResultInfo, mode);
    F(ScopeResultInfo, count); F(ScopeResultInfo, held); F(ScopeResultInfo, complete);
    end();
    begin("SpectrumResultInfo", sizeof(SpectrumResultInfo));
    F(SpectrumResultInfo, rejected_segments);
    end();
    begin("HarmonicsResultInfo", sizeof(HarmonicsResultInfo));
    F(HarmonicsResultInfo, request); F(HarmonicsResultInfo, first_index); F(HarmonicsResultInfo, frames);
    F(HarmonicsResultInfo, window); F(HarmonicsResultInfo, input); F(HarmonicsResultInfo, reference);
    F(HarmonicsResultInfo, mask); F(HarmonicsResultInfo, harmonics); F(HarmonicsResultInfo, frequency);
    F(HarmonicsResultInfo, delta);
    end();
    begin("ZoomResultInfo", sizeof(ZoomResultInfo));
    F(ZoomResultInfo, generation); F(ZoomResultInfo, epoch); F(ZoomResultInfo, first_out); F(ZoomResultInfo, lost);
    F(ZoomResultInfo, centre_hz); F(ZoomResultInfo, tag); F(ZoomResultInfo, progress_enbw_hz);
    F(ZoomResultInfo, state); F(ZoomResultInfo, demod); F(ZoomResultInfo, stages); F(ZoomResultInfo, lines);
    F(ZoomResultInfo, progress); F(ZoomResultInfo, rows); F(ZoomResultInfo, records_per_row);
    F(ZoomResultInfo, flags); F(ZoomResultInfo, tau);
    end();
    begin("CorrResultInfo", sizeof(CorrResultInfo));
    F(CorrResultInfo, generation); F(CorrResultInfo, rejected); F(CorrResultInfo, output_lost);
    F(CorrResultInfo, offset_frames); F(CorrResultInfo, tag); F(CorrResultInfo, rows); F(CorrResultInfo, lags);
    F(CorrResultInfo, center); F(CorrResultInfo, estimator); F(CorrResultInfo, state); F(CorrResultInfo, offset_source);
    F(CorrResultInfo, max_entries); F(CorrResultInfo, reserved);
    end();
    begin("XResponseResultInfo", sizeof(XResponseResultInfo));
    F(XResponseResultInfo, run_id); F(XResponseResultInfo, segments); F(XResponseResultInfo, rejected);
    F(XResponseResultInfo, breaks); F(XResponseResultInfo, missed); F(XResponseResultInfo, equivalent);
    F(XResponseResultInfo, delay_frames); F(XResponseResultInfo, tau_w_s); F(XResponseResultInfo, nfft);
    F(XResponseResultInfo, hop); F(XResponseResultInfo, mode); F(XResponseResultInfo, response_channel);
    F(XResponseResultInfo, reference_channel); F(XResponseResultInfo, first_bin); F(XResponseResultInfo, hits);
    F(XResponseResultInfo, low_hz); F(XResponseResultInfo, high_hz); F(XResponseResultInfo, reserved);
    end();
    std::printf(",\n  \"constants\": {\"layout_version\": %u, \"directory_version\": %u, \"command_version\": %u, "
                "\"max_streams\": %u, \"sample_type_float32\": %u, \"results_version\": %u, \"max_result_slots\": %u, "
                "\"results_header_bytes\": %llu, \"result_buffer_header_bytes\": %llu, \"meter_columns\": %u, "
                "\"harmonics_slot\": %u, \"harmonics_columns\": %u, \"zoom_slot\": %u, \"zoom_values\": %u, "
                "\"corr_slot\": %u, \"corr_values\": %u, \"xresponse_slot\": %u, \"xresponse_rows\": %u, "
                "\"xresponse_bins\": %u, \"devices_version\": %u}",
                kLayoutVersion, kDirectoryLayoutVersion, kCommandLayoutVersion, kMaxStreams, kSampleTypeFloat32,
                kResultsLayoutVersion, kMaxResultSlots, static_cast<unsigned long long>(kResultsHeaderBytes),
                static_cast<unsigned long long>(kResultBufferHeaderBytes), kMeterColumns, kHarmonicsSlot,
                kHarmonicsColumns, kZoomSlot, kZoomValues, kCorrSlot, kCorrValues, kXResponseSlot, kXRows, kXMaxBins,
                kDeviceListVersion);
    std::printf("\n}\n");
    return 0;
}
