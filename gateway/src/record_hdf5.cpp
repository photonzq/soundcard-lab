// Native equivalent of datafiles.export_hdf5, with bounded memory for the samples and block records.
#include "record_files.h"

#ifdef GATEWAY_HAS_HDF5
#include <algorithm>
#include <cstddef>
#include <mutex>
#include <vector>
#include <hdf5.h>

#include "block_log.h"
#include "file_io.h"  // fopen_path

namespace {

struct H5Handle {
    hid_t id;
    herr_t (*close)(hid_t);
    ~H5Handle() { if (id >= 0) close(id); }
    bool valid() const { return id >= 0; }
};

bool attribute(hid_t object, const char* key, hid_t type, const void* data) {
    const H5Handle space{H5Screate(H5S_SCALAR), H5Sclose};
    if (!space.valid()) return false;
    const H5Handle attr{H5Acreate2(object, key, type, space.id, H5P_DEFAULT, H5P_DEFAULT), H5Aclose};
    return attr.valid() && H5Awrite(attr.id, type, data) >= 0;
}

bool text_attribute(hid_t object, const char* key, const std::string& text) {
    const H5Handle type{H5Tcopy(H5T_C_S1), H5Tclose};
    if (!type.valid() || H5Tset_cset(type.id, H5T_CSET_UTF8) < 0 || H5Tset_size(type.id, H5T_VARIABLE) < 0)
        return false;
    const char* value = text.c_str();
    return attribute(object, key, type.id, &value);
}

// The raw input already has little-endian elements. Use the file type as the memory type to preserve every bit.
bool copy_dataset(hid_t data, hid_t space, hid_t type, const std::string& source, int rank,
                  hsize_t frames, hsize_t channels, size_t frame_bytes) {
    if (frames == 0) return true;
    if (source.empty()) return false;
    FilePtr in(fopen_path(fs_path(source), "rb"));
    if (!in) return false;
    const auto count = std::max<hsize_t>(1, (4 * 1024 * 1024) / frame_bytes);
    std::vector<char> buffer(static_cast<size_t>(std::min(count, frames)) * frame_bytes);
    for (hsize_t first = 0; first < frames;) {
        const hsize_t n = std::min(count, frames - first);
        const hsize_t span[] = {n, channels}, offset[] = {first, 0};
        if (std::fread(buffer.data(), 1, static_cast<size_t>(n) * frame_bytes, in.get()) !=
                static_cast<size_t>(n) * frame_bytes ||
            H5Sselect_hyperslab(space, H5S_SELECT_SET, offset, nullptr, span, nullptr) < 0) return false;
        const H5Handle mem{H5Screate_simple(rank, span, nullptr), H5Sclose};
        if (!mem.valid() || H5Dwrite(data, type, mem.id, space, H5P_DEFAULT, buffer.data()) < 0) return false;
        first += n;
    }
    return true;
}

bool samples_dataset(hid_t file, const std::string& raw, hsize_t frames, hsize_t channels, double rate, int64_t first) {
    const hsize_t shape[] = {frames, channels};
    const H5Handle space{H5Screate_simple(2, shape, nullptr), H5Sclose};
    const H5Handle props{H5Pcreate(H5P_DATASET_CREATE), H5Pclose};
    if (!space.valid() || !props.valid()) return false;
    const hsize_t chunk[] = {std::min<hsize_t>(frames, 65536), channels};
    if (frames && H5Pset_chunk(props.id, 2, chunk) < 0) return false;
    const H5Handle data{H5Dcreate2(file, "samples", H5T_IEEE_F32LE, space.id, H5P_DEFAULT, props.id, H5P_DEFAULT),
                        H5Dclose};
    return data.valid() && attribute(data.id, "sample_rate", H5T_NATIVE_DOUBLE, &rate) &&
           attribute(data.id, "first_index", H5T_NATIVE_INT64, &first) &&
           text_attribute(data.id, "unit", "full scale = 1") &&
           copy_dataset(data.id, space.id, H5T_IEEE_F32LE, raw, 2, frames, channels,
                        static_cast<size_t>(channels) * sizeof(float));
}

bool block_dataset(hid_t file, const std::string& path, hsize_t count) {
    const H5Handle type{H5Tcreate(H5T_COMPOUND, sizeof(BlockRecord)), H5Tclose};
    if (!type.valid() ||
        H5Tinsert(type.id, "first_index", offsetof(BlockRecord, first_index), H5T_STD_U64LE) < 0 ||
        H5Tinsert(type.id, "device_position", offsetof(BlockRecord, device_position), H5T_STD_U64LE) < 0 ||
        H5Tinsert(type.id, "qpc_100ns", offsetof(BlockRecord, qpc_100ns), H5T_STD_U64LE) < 0 ||
        H5Tinsert(type.id, "frames", offsetof(BlockRecord, frames), H5T_STD_U32LE) < 0 ||
        H5Tinsert(type.id, "flags", offsetof(BlockRecord, flags), H5T_STD_U32LE) < 0) return false;
    const H5Handle space{H5Screate_simple(1, &count, nullptr), H5Sclose};
    if (!space.valid()) return false;
    const H5Handle data{H5Dcreate2(file, "blocks", type.id, space.id, H5P_DEFAULT, H5P_DEFAULT, H5P_DEFAULT), H5Dclose};
    return data.valid() && copy_dataset(data.id, space.id, type.id, path, 1, count, 1, sizeof(BlockRecord));
}

bool missed_dataset(hid_t file, yyjson_val* rows) {
    std::vector<int64_t> missed;
    size_t i, n;
    yyjson_val* pair;
    yyjson_arr_foreach(rows, i, n, pair) {
        if (yyjson_arr_size(pair) != 2) return false;
        missed.push_back(yyjson_get_sint(yyjson_arr_get(pair, 0)));
        missed.push_back(yyjson_get_sint(yyjson_arr_get(pair, 1)));
    }
    const hsize_t shape[] = {missed.size() / 2, 2};
    const H5Handle space{H5Screate_simple(2, shape, nullptr), H5Sclose};
    if (!space.valid()) return false;
    const H5Handle data{H5Dcreate2(file, "missed", H5T_STD_I64LE, space.id, H5P_DEFAULT, H5P_DEFAULT, H5P_DEFAULT),
                        H5Dclose};
    return data.valid() && (missed.empty() ||
        H5Dwrite(data.id, H5T_NATIVE_INT64, H5S_ALL, H5S_ALL, H5P_DEFAULT, missed.data()) >= 0);
}

}  // namespace
#endif

std::mutex& rec_hdf5_lock() {
    static std::mutex mu;
    return mu;
}

bool rec_hdf5_available() {
#ifdef GATEWAY_HAS_HDF5
    return true;
#else
    return false;
#endif
}

bool rec_export_hdf5(const std::string& sidecar, const std::string& out_given, RecExport* result) {
    *result = {};
#ifdef GATEWAY_HAS_HDF5
    // HDF5 builds can be non-thread-safe. Serialize its calls while allowing WAV and recording to proceed.
    const std::lock_guard lock(rec_hdf5_lock());
    std::string text;
    if (!read_file(sidecar, &text)) {
        result->error = "the recording sidecar could not be read";
        return false;
    }
    const RecordJson doc(yyjson_read(text.data(), text.size(), 0), yyjson_doc_free);
    auto* side = yyjson_doc_get_root(doc.get());
    auto* files = yyjson_obj_get(side, "files");
    const char* raw_name = yyjson_get_str(yyjson_obj_get(files, "samples"));
    const char* block_name = yyjson_get_str(yyjson_obj_get(files, "blocks"));
    const auto folder = path_parent(sidecar);
    const auto raw = raw_name ? rec_local_file(folder, raw_name) : "";
    const auto blocks = block_name ? rec_local_file(folder, block_name) : "";
    const uint64_t channels = yyjson_get_uint(yyjson_obj_get(side, "channels"));
    const double rate = yyjson_get_num(yyjson_obj_get(side, "sample_rate"));
    const int64_t first = yyjson_get_sint(yyjson_obj_get(side, "first_index"));
    if (raw.empty() || blocks.empty() || channels == 0 || channels > UINT16_MAX || rate <= 0) {
        result->error = "the sidecar does not describe a valid raw recording";
        return false;
    }
    std::error_code ec;
    const auto bytes = std::filesystem::file_size(fs_path(raw), ec);
    if (ec) {
        result->error = "the raw samples could not be read";
        return false;
    }
    uint64_t block_count = 0;
    if (path_is_file(blocks)) {
        const auto block_bytes = std::filesystem::file_size(fs_path(blocks), ec);
        if (ec || block_bytes % sizeof(BlockRecord) != 0) {
            result->error = "the recording's block metadata is incomplete";
            return false;
        }
        block_count = block_bytes / sizeof(BlockRecord);
    }
    const uint64_t frames = bytes / (channels * sizeof(float));
    const auto out = out_given.empty() ? path_with_suffix(raw, ".h5") : out_given;
    const auto temp = rec_export_temp(out);
    const hid_t file = H5Fcreate(temp.c_str(), H5F_ACC_EXCL, H5P_DEFAULT, H5P_DEFAULT);
    if (file < 0) {
        result->error = "the temporary HDF5 file could not be opened";
        return false;
    }
    const bool written = text_attribute(file, "sidecar_json", text) &&
        samples_dataset(file, raw, frames, channels, rate, first) &&
        block_dataset(file, blocks, block_count) &&
        missed_dataset(file, yyjson_obj_get(side, "missed"));
    const bool closed = H5Fclose(file) >= 0;
    if (!written || !closed) result->error = "the HDF5 recording could not be written";
    else if (replace_file(temp, out, &result->error)) {
        *result = {out, "h5", frames, ""};
        return true;
    }
    path_unlink(temp);
    return false;
#else
    (void)sidecar;
    (void)out_given;
    result->error = "HDF5 support is unavailable in this build.";
    return false;
#endif
}
