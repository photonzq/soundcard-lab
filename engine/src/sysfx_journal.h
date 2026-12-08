// The journal of system settings the engine has changed, so that every change is undone even after a crash
// (notes/framework/interfaces.md, Section 17.3). Before the engine changes an endpoint's setting it notes the
// endpoint and the value it found; after restoring the value it removes the note; at start-up it restores every note
// left behind. The first value noted for an endpoint is kept: changing an endpoint twice does not overwrite the value
// to return to.
//
// The file is plain text, one line per endpoint: the previous value (0, 1, or -1 for "not set"), a tab, and the
// endpoint's identifier in UTF-8. It is rewritten through a temporary file and a rename, so it is never half written.
#pragma once

#include <cstdint>

constexpr uint32_t kJournalMax = 32;
constexpr uint32_t kJournalIdLen = 256;

struct JournalEntry {
    int32_t previous;          // 0, 1, or -1 if the endpoint had no value
    char id[kJournalIdLen];    // endpoint identifier, UTF-8
};

// Read the journal; a missing file is an empty journal. Returns the number of entries, or -1 if the file is unreadable.
int journal_load(const char* path, JournalEntry* out, uint32_t max);
// Note an endpoint and its previous value, unless it is noted already (then the first value stays). Returns 0 or -1.
int journal_add(const char* path, const char* id, int32_t previous);
// The noted previous value of an endpoint; returns false if it is not noted.
bool journal_find(const char* path, const char* id, int32_t* previous);
// Remove an endpoint's note. Returns 0 (also if it was not noted) or -1.
int journal_remove(const char* path, const char* id);
