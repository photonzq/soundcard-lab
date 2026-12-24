#include "instance.h"

#include <filesystem>

#include "record_files.h"  // fs_path, fs_text: UTF-8 paths

#ifndef _WIN32
#include <unistd.h>
#endif

static unsigned g_instance = 1;

void gw_set_instance(unsigned instance) { g_instance = instance < 1 ? 1 : instance; }

unsigned gw_instance() { return g_instance; }

std::string gw_directory_name(unsigned instance) {
#ifdef _WIN32
    std::string name = "Local\\scm-engine";
#else
    std::string name = "/scm-" + std::to_string(static_cast<unsigned>(getuid())) + "-engine";
#endif
    if (instance > 1) name += "-" + std::to_string(instance);
    return name;
}

std::string gw_instance_folder(const std::string& folder) {
    if (g_instance <= 1) return folder;
    return fs_text(fs_path(folder) / std::to_string(g_instance));
}
