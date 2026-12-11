// Replies by origin (notes/framework/interfaces.md, Section 8.3): every reply the gateway keeps for the state message
// is tagged with the number of the page connection whose request it answers, and the state's field `replies` names
// those numbers by the replies' paths, so that a page shows only its own replies.
//
// The page a reply answers is the origin of the code that stores it. Each thread has its own origin: the core sets it
// while it handles a page's message (handle in gw_core.cpp), a task spawned meanwhile keeps it (gw_spawn), and a part
// sets it for the code that continues a run a page started (an impedance sweep's end, a recording's exports). The main
// loop, the routes and the engine's own events have none, so the replies they make have no tag. Since the origin
// belongs to the thread, a request that waits for the engine (gw_cmd releases the lock) keeps its origin, and the
// threads that run meanwhile keep theirs.
//
// A reply kept in a variable of a part is a GwReply: assigning text tags it with the origin, the same text again
// included, and text cleared to empty has no tag, so that no place that stores a reply can forget its tag. A reply kept
// in the store (json.h) is tagged where it is stored, with gw_reply_tag. The state message carries the tags of the
// replies whose stored text is not empty.
#pragma once

#include <string>

#include "json.h"

// The page connection whose request the running code answers, 0 for none (the gateway's own replies, which every page
// that shows their panel shows), or kGwRouteOrigin for a request that came without a page connection, over an HTTP
// route: the route's own answer carries its reply, so the reply it stores is tagged with this number, which names no
// page, and no page shows it.
constexpr int kGwRouteOrigin = -2;
int gw_origin();

// The origin for a block of code, put back at its end: the core's handling of a page message, and a run's continuation
// with the number of the page that started the run.
struct GwOrigin {
    explicit GwOrigin(int page);
    ~GwOrigin();
    GwOrigin(const GwOrigin&) = delete;
    GwOrigin& operator=(const GwOrigin&) = delete;
    int saved;
};

// A reply kept for the state message: its text and the page connection whose request it answers (0: none). It reads
// as the text it holds.
struct GwReply {
    std::string text;
    int page = 0;

    GwReply& operator=(const std::string& s);  // the text, tagged with gw_origin(); empty text has no tag
    GwReply& operator=(const char* s);
    GwReply& operator+=(const std::string& s);  // the reply made longer, tagged again
    void set(const std::string& s, int from_page);  // the text with a given tag (a run's page)
    void clear() { *this = std::string(); }
    bool empty() const { return text.empty(); }
    const char* c_str() const { return text.c_str(); }
    operator const std::string&() const { return text; }
};

// A reply kept in the store, tagged where it is stored: path is the reply's field in the state message (its keys from
// the root joined by dots, a list's element by its index from 0), text the text stored; page -1 takes gw_origin().
// Empty text or page 0 removes the tag; kGwRouteOrigin keeps it.
void gw_reply_tag(const std::string& path, const std::string& text, int page = -1);

// The state message's field obj[key] of a reply kept as a GwReply, with its tag under path.
void jset_reply(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, const GwReply& r, const std::string& path);

// The state's field `replies` (core): every tagged path whose text in the message m is the text tagged and not empty.
// A tag whose text the state no longer carries is dropped (a reply replaced by one stored without a tag).
void gw_replies_state(yyjson_mut_doc* d, yyjson_mut_val* m);
// Every tag dropped (the core's start, for checks that start again).
void gw_replies_reset();

// The message {"type": "page", "id": N} that tells a page connection its number (interfaces.md, Section 8); the server
// queues it before the connection can receive anything else.
std::string gw_page_id_message(int page);
