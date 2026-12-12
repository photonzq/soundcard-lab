// File playback through a streaming source (SRC_STREAM; framework plan, Section 48.2; interfaces.md, Section 12.1): a
// player makes one playback mapping (engine/src/playback.h) of up to 8 channels, each filled from one channel of a file
// (the channels may come from one file, as both channels of a two-channel file, or from several, as two one-channel
// files played together), fills it ahead on a feeder thread of its own (read, picked, resampled to the output's rate),
// and carries out the page's pause, seek and loop for all its channels at once, and each channel's routing and gain.
// The generator part (generator.cpp) sends the engine's commands (CMD_STREAM_OPEN, CMD_SOURCE_SET with SRK_STREAM),
// keeps a player per group of Generator rows that play together, and reports its status in those rows. The feeder
// thread never takes the gateway's lock; the calls below take the player's own.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "arb_stream.h"

struct StreamPlayer;

struct StreamChannelRequest {
    std::string path;      // the file (a WAV/RF64 file or a recording's sidecar), already resolved and checked
    std::string label;     // its name as the page shows it
    int file_channel = 0;  // 0-based, -1 the mean of every channel
    double gain = 1.0;     // linear
    uint32_t mask = 0;     // the outputs (bit c: output c + 1); 0 silent
};

struct StreamRequest {
    std::vector<StreamChannelRequest> channels;  // the ring's channels in order, 1 to 8
    int rate_mode = 0;                           // ArbRateMode: 0 resample, 1 native, 2 refuse
    bool loop = false;
    double start_s = 0.0;    // where to start, in seconds of the files
    double out_rate = 0.0;   // the output stream's rate (Hz)
};

struct StreamFileView {
    std::string label, format, note;
    double rate = 0.0, duration_s = 0.0;  // the file's rate, and how long it plays at the output
    uint32_t channels = 0;
    bool resampled = false;
};

struct StreamStatusView {
    bool active = false;
    std::string state, error;
    double duration_s = 0.0, position_s = 0.0, fill_s = 0.0, out_rate = 0.0;
    uint64_t underruns = 0, starved_frames = 0, loops = 0;
    bool loop = false, paused = false;
    int64_t open_id = 0;
    std::vector<StreamFileView> files;  // one per file, in the order of first use
    std::vector<int> file_of;           // each ring channel's file
};

struct StreamPlayerFree {
    void operator()(StreamPlayer* p) const;  // stops the feeder and closes the gateway's view of the mapping
};
using StreamPlayerPtr = std::unique_ptr<StreamPlayer, StreamPlayerFree>;

// Probe the files, make the mapping, route each channel and fill it ahead (about a second, synchronously). On success
// the mapping's name and the player's number are what CMD_STREAM_OPEN sends. Call sp_run once the engine plays it.
StreamPlayerPtr sp_prepare(const StreamRequest& req, std::string* mapping, int64_t* open_id, std::string* err);
void sp_run(StreamPlayer* p);                                     // start the feeder thread
void sp_pause(StreamPlayer* p, bool pause);                       // the engine ramps out (or in) at once
bool sp_seek(StreamPlayer* p, double seconds, std::string* err);  // carried out by the feeder (flush, then refill)
void sp_set_loop(StreamPlayer* p, bool loop);
void sp_set_channel(StreamPlayer* p, uint32_t channel, double gain, uint32_t mask);  // faded by the engine over a block
StreamStatusView sp_status(StreamPlayer* p);
// The engine said the source ended or was stopped: the feeder stops (the mapping stays until the player is freed).
void sp_mark_stopped(StreamPlayer* p, const char* state);
