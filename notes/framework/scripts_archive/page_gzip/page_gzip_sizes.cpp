// The pages' files compressed as the gateway compresses them (gateway/src/page_gzip.cpp, zlib-ng at level 6): for
// every HTML, script, style sheet, JSON and SVG file under the folder given, a line "<path below it>\t<bytes>\t<bytes
// sent with gzip>" (the file's own size when gzip would not shorten it). page_gzip_pages.py sums them per page
// (framework_plan.md, Section 43.3, item 2). Built with page_gzip.cpp, SCM_ZLIBNG defined and the static zlib-ng, as
// page_gzip_sizes_build.cmd does.
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

#include "page_gzip.h"

int main(int argc, char** argv) {
    if (argc < 2 || !page_gzip_available()) {
        std::fprintf(stderr, "usage: page_gzip_sizes <folder of the pages> (built with zlib-ng)\n");
        return 2;
    }
    const std::filesystem::path root(argv[1]);
    for (const auto& e : std::filesystem::recursive_directory_iterator(root)) {
        if (!e.is_regular_file()) continue;
        const std::string ext = e.path().extension().string();
        if (ext != ".html" && ext != ".js" && ext != ".css" && ext != ".json" && ext != ".svg") continue;
        std::ifstream f(e.path(), std::ios::binary);
        const std::string body((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        std::string gz;
        const bool shorter = page_gzip_store(e.path().string(), "\"measure\"", body, &gz);
        std::printf("%s\t%zu\t%zu\n", std::filesystem::relative(e.path(), root).generic_string().c_str(), body.size(),
                    shorter ? gz.size() : body.size());
    }
    return 0;
}
