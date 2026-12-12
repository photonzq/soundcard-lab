"""The recorder after a failed write (a full disk, or a file at its file system's size limit, FAT32's 4 GiB - 1 byte):
the sample file is cut to the whole frames that reached it, and the sidecar counts exactly those, so that the file, the
sidecar and an export agree (gateway/recorder/recorder_core.cpp, write_loop). Run from the repository's root."""
from pathlib import Path
p = Path("gateway/recorder/recorder_core.cpp"); raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
o = """    if (failed) {  // a failing disk: the copy step sees it through the status
        std::lock_guard<std::mutex> lock(r->mu);
        r->error = err;
        r->has_error = true;
        r->ended = "write error";
    }"""
n = """    if (failed) {  // a failing disk, or a file at its file system's limit: the copy step sees it through the status
        // What reached the sample file is a prefix of the frames written, which may end inside a frame (FAT32 stops a
        // file at 4 GiB - 1 byte) or reach past the frames counted (part of the write that failed). The file keeps its
        // whole frames and the sidecar counts exactly those, so that the file, the sidecar and an export agree.
        std::error_code ec;
        const std::filesystem::path path = fs_path(rec_path(r, ".f32"));
        const uint64_t size = std::filesystem::file_size(path, ec);
        uint64_t whole = 0;
        if (!ec) {
            whole = size / r->frame_bytes;
            if (whole * r->frame_bytes != size) std::filesystem::resize_file(path, whole * r->frame_bytes, ec);
        }
        std::lock_guard<std::mutex> lock(r->mu);
        if (!ec) r->written_frames = whole;
        r->error = err;
        r->has_error = true;
        r->ended = "write error";
    }"""
assert s.count(o) == 1
s = s.replace(o, n)
o2 = "#include <cstring>\n"
assert s.count(o2) == 1
s = s.replace(o2, "#include <cstring>\n#include <filesystem>\n#include <system_error>\n")
p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", p)
