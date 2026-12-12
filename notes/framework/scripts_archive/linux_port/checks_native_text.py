"""The gateway checks compare with references written on Windows; on Linux files_check and impedance_check failed on
platform differences alone (seen on the Linux machine, 2026 checks run): the gateway writes its text files with LF and
its paths with slashes there, where the Windows references have CRLF and backslashes, and two CSVs differ in a last
digit where a calibration factor differs in its last bit (24.50907468880581 against 24.509074688805814). The checks
now read the references in the platform's own form: CRLF as LF for the files the gateway writes (snapshots, their zip
and download, the saved impedance sets), the listing's byte counts less one per CRLF, the JSON paths' escaped
backslash as a slash; and the trace CSVs and calexport compare equal outside the numbers, each number within 1e-12
relative, as impedance_check's check_layout does. On Windows every reference is used as it is.
Each edit is an exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/linux_port/checks_native_text.py
"""
import sys

FILES = "gateway/checks/files_check.cpp"
IMP = "gateway/checks/impedance_check.cpp"

HELPERS = r'''
// ---- the references in the platform's own form ---------------------------------------------------------------------
// The references were written on Windows, where the gateway writes its text files with CRLF line ends and its paths
// with backslashes, as the Python gateway did. Elsewhere it writes LF and slashes, so a reference is read there in
// that form, and the texts are still compared whole; on Windows each reference is used as it is.

static std::string native_eol(const std::string& ref) {
#ifdef _WIN32
    return ref;
#else
    return replace_all(ref, "\r\n", "\n");
#endif
}

// A JSON text's paths: the escaped backslash of a Windows path as the slash of the others.
static std::string native_json_paths(const std::string& ref) {
#ifdef _WIN32
    return ref;
#else
    return replace_all(ref, "\\\\", "/");
#endif
}

// The snapshots' listing with each file's size in the platform's line ends: less one byte per CRLF of the file's text
// in the reference's "files" where the gateway writes LF.
static std::string native_listing(yyjson_val* listing, yyjson_val* files) {
#ifdef _WIN32
    (void)files;
    return dumps(listing);
#else
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* l = yyjson_val_mut_copy(md, listing);
    yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(l);
    yyjson_mut_val* s;
    while ((s = yyjson_mut_arr_iter_next(&it)) != nullptr) {
        yyjson_val* texts = get(files, yyjson_mut_get_str(yyjson_mut_obj_get(s, "name")));
        yyjson_mut_arr_iter fi = yyjson_mut_arr_iter_with(yyjson_mut_obj_get(s, "files"));
        yyjson_mut_val* f;
        while ((f = yyjson_mut_arr_iter_next(&fi)) != nullptr) {
            yyjson_val* text = get(texts, yyjson_mut_get_str(yyjson_mut_obj_get(f, "file")));
            yyjson_mut_val* b = yyjson_mut_obj_get(f, "bytes");
            if (text == nullptr || b == nullptr || !yyjson_mut_is_uint(b)) continue;
            const std::string t = str(text);
            uint64_t crlf = 0;
            for (size_t k = 0; k + 1 < t.size(); ++k) crlf += t[k] == '\r' && t[k + 1] == '\n';
            yyjson_mut_set_uint(b, yyjson_mut_get_uint(b) - crlf);
        }
    }
    const std::string out = py_json(l, -1);
    yyjson_mut_doc_free(md);
    return out;
#endif
}

// A text compared equal outside its numbers, each number within a relative tolerance and of the same kind (integer or
// not), as impedance_check's check_layout: a last digit may differ where a value differs in its last bit, which the C
// libraries' pow, exp and log10 make happen between platforms.
static void check_text_numbers(const std::string& name, const std::string& v, const std::string& r, double tol) {
    size_t i = 0, j = 0;
    double worst = 0.0;
    std::string wv, wr;
    bool same = true;
    auto starts_number = [](const std::string& s, size_t k) {
        return k < s.size() && (std::isdigit(static_cast<unsigned char>(s[k])) ||
                                (s[k] == '-' && k + 1 < s.size() && std::isdigit(static_cast<unsigned char>(s[k + 1]))));
    };
    while (same && i < v.size() && j < r.size()) {
        if (starts_number(v, i) && starts_number(r, j)) {
            char *ev = nullptr, *er = nullptr;
            const double a = std::strtod(v.c_str() + i, &ev), b = std::strtod(r.c_str() + j, &er);
            const size_t ni = static_cast<size_t>(ev - v.c_str()), nj = static_cast<size_t>(er - r.c_str());
            const bool int_a = v.substr(i, ni - i).find_first_of(".eE") == std::string::npos;
            const bool int_b = r.substr(j, nj - j).find_first_of(".eE") == std::string::npos;
            const double e = int_a != int_b ? INFINITY : a == b ? 0.0 : std::fabs(a - b) / (std::fabs(b) + 1e-300);
            if (e > worst) {
                worst = e;
                wv = v.substr(i, ni - i);
                wr = r.substr(j, nj - j);
            }
            i = ni;
            j = nj;
        } else if (v[i] == r[j]) {
            ++i;
            ++j;
        } else {
            same = false;
            wv = clip(v.substr(i > 10 ? i - 10 : 0));
            wr = clip(r.substr(j > 10 ? j - 10 : 0));
        }
    }
    same = same && i == v.size() && j == r.size();
    char eb[32], tb[32];
    std::snprintf(eb, sizeof(eb), "%.3g", same ? worst : INFINITY);
    std::snprintf(tb, sizeof(tb), "%.3g", tol);
    report(same && worst <= tol, name + " (equal outside the numbers)", wv.empty() ? "equal" : wv,
           wr.empty() ? "equal" : wr, eb, tb);
}
'''

EDITS = {
    FILES: [
        ("// ---- HTTP ------------------------------------------------------------------------------------------------------------\n",
         HELPERS.lstrip("\n") + "\n// ---- HTTP ------------------------------------------------------------------------------------------------------------\n"),
        ('        check_text(round + ": " + key + ".csv", r.body, str(v));\n',
         '        check_text_numbers(round + ": " + key + ".csv", r.body, str(v), 1e-12);\n'),
        ('        check_text(label + ": the state\'s files record", value, dumps(get(step, "state")));\n',
         '        check_text(label + ": the state\'s files record", value, native_json_paths(dumps(get(step, "state"))));\n'),
        ('            check_text(std::string("snapshot ") + yyjson_get_str(k) + "/" + yyjson_get_str(fk), text, str(fv));\n',
         '            check_text(std::string("snapshot ") + yyjson_get_str(k) + "/" + yyjson_get_str(fk), text,\n'
         '                       native_eol(str(fv)));\n'),
        ('    check_text("listing: the snapshots (name, time, files, traces)", py_json(sorted, -1), dumps(get(ref, "listing")));\n',
         '    check_text("listing: the snapshots (name, time, files, traces)", py_json(sorted, -1),\n'
         '               native_listing(get(ref, "listing"), get(ref, "files")));\n'),
        ("            if (z.body.find(str(fv)) == std::string::npos) ++missing;\n",
         "            if (z.body.find(native_eol(str(fv))) == std::string::npos) ++missing;\n"),
        ('        check_text("download of " + name + "/scope.csv: the file", d.body, str(get(v, "scope.csv")));\n',
         '        check_text("download of " + name + "/scope.csv: the file", d.body, native_eol(str(get(v, "scope.csv"))));\n'),
        ('        check_text("calexport " + std::to_string(i + 1) + " " + key + " with " + src, ok ? csv : error,\n'
         '                   str(get(c, "csv")));\n',
         '        check_text_numbers("calexport " + std::to_string(i + 1) + " " + key + " with " + src, ok ? csv : error,\n'
         '                           str(get(c, "csv")), 1e-12);\n'),
    ],
    IMP: [
        ("                check_layout(nm + \": the saved set's file \" + fname, ss.str(), vstring(get(sf, \"text\")), tol);\n",
         "                // the gateway writes the file with the platform's line ends; the reference was written on Windows\n"
         "                std::string ref_text = vstring(get(sf, \"text\"));\n"
         "#ifndef _WIN32\n"
         "                for (size_t p = ref_text.find(\"\\r\\n\"); p != std::string::npos; p = ref_text.find(\"\\r\\n\", p))\n"
         "                    ref_text.erase(p, 1);\n"
         "#endif\n"
         "                check_layout(nm + \": the saved set's file \" + fname, ss.str(), ref_text, tol);\n"),
    ],
}


INCLUDES = [("#include <algorithm>\n#include <cmath>\n", "#include <algorithm>\n#include <cctype>\n#include <cmath>\n#include <cstdint>\n"),
            ("#include <cstring>\n", "#include <cstdlib>\n#include <cstring>\n")]
EDITS[FILES] = INCLUDES + EDITS[FILES]  # the number compare needs isdigit and strtod


def main():
    texts = {}
    for path, edits in EDITS.items():
        t = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in t else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if t.count(old) != 1:
                sys.exit(f"{path}: {t.count(old)} matches of {old[:70]!r}; nothing written")
            t = t.replace(old, new)
        texts[path] = t
    for path, t in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(t)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
