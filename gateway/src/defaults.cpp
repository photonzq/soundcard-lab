#include "defaults.h"

#include <cstdlib>

#include "gw.h"
#include "state_defaults.inc"

static yyjson_doc* g_defaults = nullptr;

yyjson_val* state_default(const char* key) {
    if (g_defaults == nullptr) g_defaults = yyjson_read(kStateDefaults, sizeof(kStateDefaults) - 1, 0);
    if (g_defaults == nullptr) return nullptr;
    return yyjson_obj_get(yyjson_doc_get_root(g_defaults), key);
}

yyjson_mut_val* store_default(const char* name, const char* key) {
    yyjson_mut_val* v = jcopy_imm(G->store.doc, state_default(key));
    yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(G->store.doc, name), v);
    return v;
}

yyjson_mut_val* default_copy(yyjson_mut_doc* d, const char* key) { return jcopy_imm(d, state_default(key)); }

std::string home_folder() {
#ifdef _WIN32
    const char* h = std::getenv("USERPROFILE");
#else
    const char* h = std::getenv("HOME");
#endif
    return h ? std::string(h) : std::string(".");
}
