"""preview_check compares the output readout with the Python gateway's: every value within 1e-9 as before, except each
channel's freq_hz, which the gateway now measures from the crossings with the spectrum's peak as the hint, as the main
page's readout does (perf_fixes_gateway.py, fix 5), where the reference took it from a zero-padded FFT: two estimators
of one frequency, compared within 1e-4 relative (they differed by 1.5e-8 to 1.8e-5 in the reference's cases).
Exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/perf/perf_fixes_preview_check.py
"""
import sys

PATH = "gateway/checks/preview_check.cpp"
HELPER = r'''// The output readout against the reference: every value within 1e-9, except each channel's freq_hz, which the gateway
// measures from the crossings with the spectrum's peak as the hint, as the main page's readout does, where the
// reference took it from a zero-padded FFT: two estimators of one frequency, compared within 1e-4 relative
// (performance_review.md). The rest is then compared with the reference's frequencies in place.
static void check_out_readout(const std::string& name, const std::string& text, yyjson_val* ref) {
    yyjson_doc* ad = yyjson_read(text.data(), text.size(), 0);
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* a = ad ? yyjson_val_mut_copy(md, yyjson_doc_get_root(ad)) : nullptr;
    yyjson_val* rc = J(ref, "channels");
    yyjson_mut_val* ac = a ? yyjson_mut_obj_get(a, "channels") : nullptr;
    if (ac != nullptr && rc != nullptr && yyjson_mut_arr_size(ac) == yyjson_arr_size(rc)) {
        for (size_t c = 0; c < yyjson_arr_size(rc); ++c) {
            yyjson_mut_val* av = yyjson_mut_obj_get(yyjson_mut_arr_get(ac, c), "freq_hz");
            yyjson_val* rv = J(yyjson_arr_get(rc, c), "freq_hz");
            if (av != nullptr && rv != nullptr && yyjson_mut_is_num(av) && yyjson_is_num(rv)) {
                const double y = yyjson_get_num(rv);
                check_num(name + ".channels[" + std::to_string(c) + "].freq_hz, from the crossings with a hint",
                          yyjson_mut_get_num(av), y, 1e-4 * std::fabs(y));
                yyjson_mut_set_real(av, y);
            }
        }
    }
    yyjson_doc* back = a != nullptr ? yyjson_mut_val_imut_copy(a, nullptr) : nullptr;
    check_json(name, back != nullptr ? yyjson_doc_get_root(back) : nullptr, ref, 1e-9, 1e-9, false);
    if (back != nullptr) yyjson_doc_free(back);
    yyjson_mut_doc_free(md);
    if (ad != nullptr) yyjson_doc_free(ad);
}

'''
EDITS = [
    ("// The state message's preview field.\n", HELPER + "// The state message's preview field.\n"),
    ('                check_json_text(sname + " (check): out_readout", preview_readout_text(), J(r, "readout"), 1e-9, 1e-9, false);\n',
     '                check_out_readout(sname + " (check): out_readout", preview_readout_text(), J(r, "readout"));\n'),
    ('                check_json_text(sname + " (tick): out_readout", preview_readout_text(), J(r, "readout"), 1e-9, 1e-9, false);\n',
     '                check_out_readout(sname + " (tick): out_readout", preview_readout_text(), J(r, "readout"));\n'),
]


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in t else "\n"
    for old, new in EDITS:
        old, new = old.replace("\n", eol), new.replace("\n", eol)
        if t.count(old) != 1:
            sys.exit(f"{t.count(old)} matches of {old[:70]!r}; nothing written")
        t = t.replace(old, new)
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print(f"{PATH}: {len(EDITS)} edits")


if __name__ == "__main__":
    main()
