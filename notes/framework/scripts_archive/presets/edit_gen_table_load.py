"""The waveform table route's work as a function a preset's loader can call too (framework_plan.md, Sections 86.12
and 86.14): in gateway/src/generator.cpp, r_gen_table keeps its parsing of the request and calls table_load, which does
everything from the slot's check on (the preset, text, folder and upload modes, the preparation, the slot's fields and
the engine) and returns the HTTP status with the error or the reply's text; gen_table_load (generator.h) calls it for a
built-in preset or a file of the data folder without an HTTP request. The body's code is unchanged but for its error
returns (send_json_error(conn, N, X); return N; -> *error = X; return N;) and its last reply. Keeps the file's CRLF line
ends; each anchor must occur once. Run once, in gateway/src.

Run:  python edit_gen_table_load.py   (in gateway/src)
"""
import re
from pathlib import Path

p = Path("generator.cpp")
t = p.read_bytes().decode("utf-8").replace("\r\n", "\n")

start = t.index("int r_gen_table(mg_connection* conn, void*) {\n")
split = t.index("    if (slot < 0 || slot >= kGenInputSlot0) {\n", start)
end_marker = "    send_json_reply(conn, 200, d, o);\n    return 200;\n}\n"
end = t.index(end_marker, split) + len(end_marker)
head = t[start:split]  # the route's parsing, kept in the route
body = t[split:end - len(end_marker)]  # the work, moved into table_load

# the route's error returns in the work become the function's
body, n = re.subn(r"send_json_error\(conn, (\d+), (.+?)\);\n(\s*)return \1;", r"*error = \2;\n\3return \1;", body)
assert n == 15, n
assert "conn" not in body, "the work still uses the connection"

table_load = """// The table route's work (framework_plan.md, Section 86.14): the slot checked, the samples made from a built-in
// preset, pasted text, a file of the data folder or an uploaded body, prepared for the output's rate, and put into the
// source's slot and the engine. Returns the HTTP status: 200 with the reply's text in *reply, else the error in
// *error. Called without the gateway's lock, which it takes itself.
struct TableReq {
    int slot = -1;
    std::string mode, name, file, text, preset;
    int channel = 0;
    std::string rate_mode = "resample";
    bool normalize = true;
    std::string body;
};

int table_load(const TableReq& rq, std::string* error, std::string* reply) {
    int slot = rq.slot;
    const std::string& mode = rq.mode;
    std::string name = rq.name;
    const std::string& file_param = rq.file;
    const std::string& text_param = rq.text;
    const std::string& preset_param = rq.preset;
    int channel = rq.channel;
    const std::string& rate_mode_str = rq.rate_mode;
    bool normalize = rq.normalize;
    const std::string& body = rq.body;
""" + body + """    *reply = json_text(d, o);
    yyjson_mut_doc_free(d);
    return 200;
}

"""

route = head.replace("int r_gen_table(mg_connection* conn, void*) {\n",
                     "int r_gen_table(mg_connection* conn, void*) {\n", 1) + """    TableReq rq;
    rq.slot = slot;
    rq.mode = mode;
    rq.name = name;
    rq.file = file_param;
    rq.text = text_param;
    rq.preset = preset_param;
    rq.channel = channel;
    rq.rate_mode = rate_mode_str;
    rq.normalize = normalize;
    rq.body = body;
    std::string error, reply;
    const int status = table_load(rq, &error, &reply);
    if (status != 200) {
        send_json_error(conn, status, error);
        return status;
    }
    http_send(conn, 200, "application/json", reply);
    return 200;
}
"""

t = t[:start] + table_load + route + t[end:]

# the exported entry, after the anonymous namespace's end that closes the routes
anchor = "}  // namespace\n\nvoid gen_route_init() {"
assert t.count(anchor) == 1
t = t.replace(anchor, """}  // namespace

std::string gen_table_load(int slot, const std::string& mode, const std::string& what, int channel,
                           const std::string& rate_mode, bool normalize, std::string* warning) {
    TableReq rq;
    rq.slot = slot;
    rq.mode = mode;
    if (mode == "preset") rq.preset = what;
    else rq.file = what;
    rq.channel = channel;
    rq.rate_mode = rate_mode.empty() ? "resample" : rate_mode;
    rq.normalize = normalize;
    std::string error, reply;
    if (table_load(rq, &error, &reply) != 200) return error.empty() ? "refused" : error;
    if (warning != nullptr) {
        warning->clear();
        yyjson_doc* rd = yyjson_read(reply.data(), reply.size(), 0);
        yyjson_val* w = rd ? yyjson_obj_get(yyjson_doc_get_root(rd), "warning") : nullptr;
        if (w != nullptr && yyjson_is_str(w)) *warning = yyjson_get_str(w);
        if (rd) yyjson_doc_free(rd);
    }
    return "";
}

void gen_route_init() {""")
p.write_bytes(t.replace("\n", "\r\n").encode("utf-8"))
print("generator.cpp edited")
