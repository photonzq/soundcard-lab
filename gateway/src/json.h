// JSON for the gateway (yyjson): the settings the gateway keeps are JSON objects, as the Python gateway kept them in
// dictionaries, so that the state message carries them as they are; page messages arrive as read-only documents.
//
// The settings live in one mutable document, the store. A mutable document keeps every value it ever made until it
// is freed, so json_store_compact copies the store into a fresh document now and then (the main loop does it once a
// minute); pointers into the store (yyjson_mut_val*) are found again by name after a compaction, never kept across it.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "yyjson.h"

// ---- the store --------------------------------------------------------------------------------------------------------

struct JsonStore {
    yyjson_mut_doc* doc;
    yyjson_mut_val* root;  // an object: name -> settings object
};

void json_store_init(JsonStore* s);
void json_store_compact(JsonStore* s);
// The named object of the store, made empty if it does not exist.
yyjson_mut_val* store_obj(JsonStore* s, const char* name);

// ---- reading and writing objects of a mutable document ----------------------------------------------------------------

double jnum(yyjson_mut_val* obj, const char* key, double def);
int64_t jint(yyjson_mut_val* obj, const char* key, int64_t def);
bool jbool(yyjson_mut_val* obj, const char* key, bool def);
std::string jstr(yyjson_mut_val* obj, const char* key, const char* def);
bool jis_null(yyjson_mut_val* obj, const char* key);
yyjson_mut_val* jget(yyjson_mut_val* obj, const char* key);

void jset_num(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, double v);
void jset_int(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, int64_t v);
void jset_bool(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, bool v);
void jset_str(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, const std::string& v);
void jset_null(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key);
void jset_val(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, yyjson_mut_val* v);  // v made in d
// A number, or null when it is not finite (Python's None).
void jset_num_or_null(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, double v);

// A copy of a value of another document into d.
yyjson_mut_val* jcopy(yyjson_mut_doc* d, yyjson_mut_val* v);
yyjson_mut_val* jcopy_imm(yyjson_mut_doc* d, yyjson_val* v);

// The fields of src (a page's object) merged into rec (an object of d), each only where rec has the key and src's
// value is of rec's kind: a string for a string, true or false for a boolean, a finite number for a number (a whole
// number for an integer), a number or null where rec holds null, an object merged the same way, a list for a list
// (replaced whole). Keys rec lacks and values of another kind are left out and named in *refused ("key", or
// "outer.key" within an object). Returns the fields set (framework_plan.md, Section 86.14).
int jmerge_typed(yyjson_mut_doc* d, yyjson_mut_val* rec, yyjson_val* src, std::vector<std::string>* refused,
                 const std::string& prefix = "");
// The fields of src whose keys are among keys[0..n) put into rec as they are, a value replacing the old one whole;
// others are named in *refused. Returns the fields set.
int jmerge_keys(yyjson_mut_doc* d, yyjson_mut_val* rec, yyjson_val* src, const char* const* keys, int n,
                std::vector<std::string>* refused);

// Text of a value (compact JSON); NaN and infinities are written as null.
std::string json_text(yyjson_mut_doc* d, yyjson_mut_val* v);

// ---- text --------------------------------------------------------------------------------------------------------------

// The text with every invalid UTF-8 sequence replaced by U+FFFD, as Python's decode(errors="replace") does: a
// string yyjson cannot write would make the whole message null (yyjson refuses invalid UTF-8).
std::string utf8_valid(const std::string& s);
// The first n characters (code points) of valid UTF-8 text, as Python's s[:n] counts them.
std::string utf8_prefix(const std::string& s, size_t n);
// A float as Python's repr and str write it: the shortest text that reads back to the same value, fixed for
// exponents -4 to 15 with ".0" for whole numbers, else d.ddde+XX; nan, inf and -inf.
std::string py_repr(double v);

// ---- page messages (read-only documents) ------------------------------------------------------------------------------

struct Msg {
    yyjson_doc* doc;
    yyjson_val* root;  // an object
    int page;          // the page it came from (server.h), 0 if none
};

bool msg_parse(const char* text, size_t len, Msg* m);
void msg_free(Msg* m);

bool mhas(const Msg* m, const char* key);
yyjson_val* mget(const Msg* m, const char* key);
// Python's _num: the value as a number if it is one (or a numeric string), else def; NaN and infinities give def.
double mnum(const Msg* m, const char* key, double def);
double vnum(yyjson_val* v, double def);
bool mbool(const Msg* m, const char* key, bool def);  // Python's bool(m[key]) of a JSON value
std::string mstr(const Msg* m, const char* key, const char* def);
bool mstr_is(const Msg* m, const char* key, const char* value);
// m[key] is a string and one of the zero-terminated list.
bool mstr_in(const Msg* m, const char* key, const char* const* values, int n);
