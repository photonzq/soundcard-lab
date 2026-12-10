#pragma once

#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

struct mg_connection;

struct RecordingZipFile {
    std::filesystem::path path;
    std::string name;
    uint64_t bytes;
};

// Send a stored ZIP64 archive directly to the client with bounded memory.
void recording_zip(mg_connection* conn, const std::string& name, const std::vector<RecordingZipFile>& files);
