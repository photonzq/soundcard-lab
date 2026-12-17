"""Gateway fra.cpp: the page's actions "align" (code 79 measuring, with the level, the time, the outputs, the response
input and the filtered input as Run sends them) and "forget" (code 79 forgetting), each answered with fra_reply; the
sweeper's refusal covers "align" as it covers "start". Run from the repository's root."""
import pathlib
p = pathlib.Path("gateway/src/fra.cpp")
raw = p.read_bytes(); crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
def rep(old, new):
    global s
    n = s.count(old)
    if n != 1: raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)
rep('''    if (action == "start" && g_sweep_running && g_sweep_running()) {
        emit_page(m->page, build_fra_reply("start", false,''',
    '''    if ((action == "start" || action == "align") && g_sweep_running && g_sweep_running()) {
        emit_page(m->page, build_fra_reply(action.c_str(), false,''')
rep('''    } else {
        return true;
    }

    const bool ok = cmd_ok(&reply);
    const bool has_run = ok && action == "start";''',
    '''    } else if (action == "align") {
        // Align delay (framework_plan.md, Section 89; interfaces.md, Section 13.5): the pilot of `seconds` at `dbfs` on
        // the outputs Run would drive, found on the response input, kept by the engine for the stepped runs that
        // follow without a reference input.
        int64_t out_ch = 0, resp_ch = 0;
        bool ok_args = parse_int_arg(mget(m, "output"), &out_ch) && parse_int_arg(mget(m, "response"), &resp_ch) &&
                       out_ch >= 0 && out_ch < 256 && resp_ch >= 0 && resp_ch < 256;
        uint64_t mask = gen_fra_outputs_mask();
        if (ok_args && mhas(m, "outputs")) {
            int64_t mo = 0;
            if (!parse_int_arg(mget(m, "outputs"), &mo)) ok_args = false;
            else if (mo != 0) mask = static_cast<uint64_t>(mo) & 0xFFFFFFFFull;
        }
        mask &= 0xFFFFFFFFull;
        if (ok_args && mask == 0) ok_args = false;
        if (!ok_args) {
            reply.status = -1;
            reply.result_code = -1;
            std::snprintf(reply.reply, sizeof(reply.reply), "Invalid alignment settings.");
        } else {
            uint32_t lowest = 0;
            while ((mask >> lowest & 1ull) == 0) ++lowest;
            uint64_t packed = (mask << 32) | static_cast<uint64_t>(lowest);
            yyjson_val* fv = mget(m, "filtered");
            if (fv != nullptr && yyjson_is_true(fv) && filter_active()) packed |= kFraFilteredBit;
            gen_set_fra_outputs_mask(static_cast<uint32_t>(mask));
            warning = gen_fra_warning(static_cast<uint32_t>(mask));
            reply = gw_cmd_v(CMD_FRA_ALIGN, 0, {mnum(m, "dbfs", 0.0), mnum(m, "seconds", 0.0)},
                             {1, static_cast<int64_t>(packed), resp_ch, 0}, "", 2.0);
            G->state_dirty = true;
        }
    } else if (action == "forget") {
        reply = gw_cmd(CMD_FRA_ALIGN, 0, {}, {2});
        if (cmd_ok(&reply)) query_align();  // the page's line follows at once
    } else {
        return true;
    }

    const bool ok = cmd_ok(&reply);
    const bool has_run = ok && (action == "start" || action == "align");''')
open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok", "crlf" if crlf else "lf")
