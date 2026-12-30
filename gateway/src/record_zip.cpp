#include "record_zip.h"

#include <algorithm>
#include <array>

#include "civetweb.h"
#include "file_io.h"  // fopen_path

namespace {
void le(std::string& out, uint64_t n, unsigned bytes) {
    for (unsigned i = 0; i < bytes; ++i) {
        out += static_cast<char>(n & 0xff);
        n >>= 8;
    }
}

uint32_t crc32(uint32_t crc, const char* data, size_t size) {
    static constexpr auto table = [] {
        std::array<uint32_t, 256> values{};
        for (uint32_t k = 0; k < values.size(); ++k) {
            uint32_t v = k;
            for (unsigned bit = 0; bit < 8; ++bit) v = (v >> 1) ^ ((v & 1) ? 0xedb88320u : 0u);
            values[k] = v;
        }
        return values;
    }();
    for (size_t i = 0; i < size; ++i) crc = (crc >> 8) ^ table[(crc ^ static_cast<unsigned char>(data[i])) & 0xff];
    return crc;
}

bool send(mg_connection* conn, const std::string& data) {
    return mg_write(conn, data.data(), data.size()) == static_cast<int>(data.size());
}

std::string zip_headers(const RecordingZipFile& f, bool central, uint32_t crc, uint64_t offset) {
    std::string out;
    le(out, central ? 0x02014b50 : 0x04034b50, 4);
    if (central) le(out, 45, 2);  // version made by
    le(out, 45, 2);               // ZIP64 version
    le(out, 8, 2);                // the data descriptor follows the entry
    le(out, 0, 2);                // stored (no compression)
    le(out, 0x00210000, 4);        // 1980-01-01
    le(out, crc, 4);
    le(out, 0xffffffff, 4);       // the real sizes are in the ZIP64 extra field
    le(out, 0xffffffff, 4);
    le(out, f.name.size(), 2);
    le(out, central ? 28 : 20, 2);
    if (central) {
        le(out, 0, 10);            // no comment, disk 0, no file attributes
        le(out, 0xffffffff, 4);    // the real local header offset follows the ZIP64 sizes
    }
    out += f.name;
    le(out, 1, 2);                // ZIP64 extra field
    le(out, central ? 24 : 16, 2);
    le(out, f.bytes, 8);
    le(out, f.bytes, 8);
    if (central) le(out, offset, 8);
    return out;
}
}  // namespace

void recording_zip(mg_connection* conn, const std::string& name, const std::vector<RecordingZipFile>& files) {
    mg_printf(conn, "HTTP/1.1 200 OK\r\nContent-Type: application/zip\r\n"
                    "Content-Disposition: attachment; filename=\"%s.zip\"\r\nCache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n", name.c_str());
    std::vector<char> buffer(1u << 20);
    std::string central;
    uint64_t offset = 0;
    for (const auto& f : files) {
        FilePtr in(fopen_path(f.path, "rb"));
        const auto head = zip_headers(f, false, 0, 0);
        if (!in || !send(conn, head)) return;
        uint32_t crc = 0xffffffff;
        for (uint64_t left = f.bytes; left > 0;) {
            const auto n = static_cast<size_t>(std::min<uint64_t>(left, buffer.size()));
            if (std::fread(buffer.data(), 1, n, in.get()) != n ||
                mg_write(conn, buffer.data(), n) != static_cast<int>(n)) return;
            crc = crc32(crc, buffer.data(), n);
            left -= n;
        }
        crc ^= 0xffffffff;
        std::string descriptor;
        le(descriptor, 0x08074b50, 4);
        le(descriptor, crc, 4);
        le(descriptor, f.bytes, 8);
        le(descriptor, f.bytes, 8);
        if (!send(conn, descriptor)) return;
        central += zip_headers(f, true, crc, offset);
        offset += head.size() + f.bytes + descriptor.size();
    }
    if (!send(conn, central)) return;
    std::string end;
    le(end, 0x06064b50, 4);
    le(end, 44, 8);                 // size of the ZIP64 end record after this field
    le(end, 45, 2);
    le(end, 45, 2);
    le(end, 0, 8);                  // current disk and central directory disk
    le(end, files.size(), 8);
    le(end, files.size(), 8);
    le(end, central.size(), 8);
    le(end, offset, 8);
    le(end, 0x07064b50, 4);         // locator of the ZIP64 end record
    le(end, 0, 4);
    le(end, offset + central.size(), 8);
    le(end, 1, 4);
    le(end, 0x06054b50, 4);
    le(end, 0, 4);
    le(end, 0xffffffff, 4);         // directory counts and sizes are supplied by the ZIP64 end record
    le(end, 0xffffffff, 4);
    le(end, 0xffffffff, 4);
    le(end, 0, 2);
    send(conn, end);
}
