#include "sysfx_journal.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

int journal_load(const char* path, JournalEntry* out, uint32_t max) {
    FILE* f = std::fopen(path, "rb");
    if (!f) return 0;  // no journal: nothing changed
    char line[kJournalIdLen + 32];
    int n = 0;
    while (std::fgets(line, sizeof(line), f)) {
        char* tab = std::strchr(line, '\t');
        if (!tab) continue;
        *tab = '\0';
        char* id = tab + 1;
        size_t len = std::strlen(id);
        while (len > 0 && (id[len - 1] == '\n' || id[len - 1] == '\r')) id[--len] = '\0';
        if (len == 0 || static_cast<uint32_t>(n) >= max) continue;
        out[n].previous = std::atoi(line);
        std::snprintf(out[n].id, sizeof(out[n].id), "%s", id);
        ++n;
    }
    std::fclose(f);
    return n;
}

static int journal_write(const char* path, const JournalEntry* e, int n) {
    if (n == 0) {
        std::remove(path);
        return 0;
    }
    std::string tmp = std::string(path) + ".tmp";
    FILE* f = std::fopen(tmp.c_str(), "wb");
    if (!f) return -1;
    for (int i = 0; i < n; ++i) std::fprintf(f, "%d\t%s\n", e[i].previous, e[i].id);
    bool ok = std::fflush(f) == 0;
    ok = (std::fclose(f) == 0) && ok;
    if (!ok) return -1;
    std::remove(path);  // rename does not replace an existing file on Windows
    return std::rename(tmp.c_str(), path) == 0 ? 0 : -1;
}

int journal_add(const char* path, const char* id, int32_t previous) {
    JournalEntry e[kJournalMax];
    int n = journal_load(path, e, kJournalMax);
    if (n < 0) return -1;
    for (int i = 0; i < n; ++i)
        if (std::strcmp(e[i].id, id) == 0) return 0;  // noted already: keep the first value
    if (n >= static_cast<int>(kJournalMax) || std::strlen(id) >= kJournalIdLen) return -1;
    e[n].previous = previous;
    std::snprintf(e[n].id, sizeof(e[n].id), "%s", id);
    return journal_write(path, e, n + 1);
}

bool journal_find(const char* path, const char* id, int32_t* previous) {
    JournalEntry e[kJournalMax];
    int n = journal_load(path, e, kJournalMax);
    for (int i = 0; i < n; ++i)
        if (std::strcmp(e[i].id, id) == 0) {
            *previous = e[i].previous;
            return true;
        }
    return false;
}

int journal_remove(const char* path, const char* id) {
    JournalEntry e[kJournalMax];
    int n = journal_load(path, e, kJournalMax);
    if (n < 0) return -1;
    int m = 0;
    for (int i = 0; i < n; ++i)
        if (std::strcmp(e[i].id, id) != 0) e[m++] = e[i];
    if (m == n) return 0;
    return journal_write(path, e, m);
}
