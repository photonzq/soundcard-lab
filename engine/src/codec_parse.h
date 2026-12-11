// An HD-Audio codec's description, as the Linux driver gives it in /proc/asound/card<n>/codec#<m>, read into its nodes
// and controls, and the kind of a mixer control worked out from the node it acts on (interfaces.md, Section 28.2).
// Portable: the text is read elsewhere, so that the checks run on any computer from a saved description.
#pragma once

#include <cstddef>
#include <cstdint>

#include "input_controls.h"

constexpr int kCodecMaxNodes = 96;
constexpr int kCodecMaxControls = 96;
constexpr int kCodecMaxConnections = 16;

enum CodecNodeType : int {
    CODEC_OTHER = 0,
    CODEC_PIN = 1,        // Pin Complex
    CODEC_INPUT = 2,      // Audio Input: a converter that records
    CODEC_MIXER = 3,      // Audio Mixer
    CODEC_SELECTOR = 4,   // Audio Selector
    CODEC_OUTPUT = 5,     // Audio Output
};

struct CodecNode {
    int nid;
    int type;              // CodecNodeType
    bool digital;          // a pin whose default configuration says "Conn = Digital"
    bool has_conn_type;    // a pin whose connection type was read
    bool streaming;        // a converter with a stream tag other than 0: it records now
    int conn[kCodecMaxConnections];
    int nconn;
    char conn_type[24];    // a pin's "Conn = ..." text, for example "1/8" or "Digital"
};

struct CodecControl {
    char name[64];  // the control's full name, for example "Mic Boost Volume"
    int nid;        // the node it is listed under
};

struct CodecInfo {
    CodecNode nodes[kCodecMaxNodes];
    int nnodes;
    CodecControl controls[kCodecMaxControls];
    int ncontrols;
    char codec[64];  // the "Codec:" line, for example "Realtek ALC283"
};

// Read a description. Returns false (with out empty) when the text holds no node at all.
bool codec_parse(const char* text, size_t len, CodecInfo* out);

const CodecNode* codec_node(const CodecInfo* c, int nid);

// The kind of the mixer element `element` (a simple element's name such as "Mic Boost" or "Capture"; its control is
// "<element> Volume"). Writes the node (-1 when the control is not listed) and, into `where`, what the kind was read
// from. A control on a converter takes the kind of the converter that records, when exactly one records.
ControlKind codec_kind(const CodecInfo* c, const char* element, int* node, char* where, size_t wn);

// Whether the control of `element` acts on the microphone in use: a control on a converter does; a control on a pin
// does when the pin is the microphone in use, `pin_in_use` (from the jacks, -1 when not known), or, when that is not
// known, when the converter that records reaches it.
bool codec_in_path(const CodecInfo* c, const char* element, int pin_in_use);

// The pin of an input whose controls carry the label `label` ("Mic", "Internal Mic", "Headset Mic"): the node of the
// control "<label> Boost Volume", -1 when there is none.
int codec_pin_of_label(const CodecInfo* c, const char* label);
