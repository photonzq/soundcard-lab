r"""Plan Section 29.10, case B of Section 29.9 as the user chose it: the Calibration page's No calibration button.

- gateway/src/calibration.cpp: the file operation `clear` removes calibration/current.txt first (refused, changing
  nothing, when it cannot), then puts the empty calibration of New in force, keeping the calibration frequency; the
  unsaved flag goes with it; the refusal of an unknown operation names `clear`.
- gateway/src/preset.cpp: a preset's `paths.calibration` given as an empty text sends `clear` and reports
  "Paths: no calibration".
- frontend/web/calibration.html and calibration.js: the button in the row of Load and Delete, asking first only while
  work that no file holds would be lost, as New does; the file panel's information says what New and No calibration do.
- frontend/web/files.html and files.js: the Files page's words on deleting the file in force name No calibration.
- The checks: gateway/checks/calibration_check.cpp (the operation, current.txt, the listing, the refusal text),
  gateway/checks/preset_check.cpp (an empty name, in a calibration folder of its own), and
  frontend/checks/calibration_page_check.js and files_page_check.js.

Idempotent: an edit whose result is already in its file is skipped; an anchor found other than once stops the script
before anything is written. Each file keeps its line endings.

Usage: python edit_clear_button.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

CLEAR_OP = '''    if (op == "clear") {
        // No calibration (plan Section 29.10): current.txt, which load_current_file reads at the next start, removed
        // first, so that a file that cannot be removed changes nothing; then New's empty calibration, the calibration
        // frequency kept; the files stay on the disk
        std::error_code ec;
        fs::remove(cal_folder() / "current.txt", ec);
        if (ec) {
            *err = "could not remove calibration/current.txt: " + ec.message();
            return false;
        }
        g_cal = make_new_file("", g_cal.f_cal_hz);
        g_eq.clear();
        reload_all_filters();
        *say_out = "no calibration in force";
        return true;
    }
    if (op == "save") {
'''

PRESET_OLD = '''        Out m("calibration");
        jset_str(m.d, m.o, "action", "file");
        jset_str(m.d, m.o, "op", "load");
        jset_str(m.d, m.o, "name", str(c));
        send(m.d, m.o);
        State st;
'''
PRESET_NEW = '''        Out m("calibration");
        jset_str(m.d, m.o, "action", "file");
        if (yyjson_is_str(c) && yyjson_get_len(c) == 0) {
            // an empty name: no calibration, as the Calibration page's No calibration (plan Section 29.10)
            jset_str(m.d, m.o, "op", "clear");
            send(m.d, m.o);
            State st;
            if (str(st("/calibration/message")).rfind("no calibration in force", 0) != 0)
                skip("paths", "the calibration was not cleared: " + str(st("/calibration/message")));
            else add("paths", "set", "Paths: no calibration");
            return;
        }
        jset_str(m.d, m.o, "op", "load");
        jset_str(m.d, m.o, "name", str(c));
        send(m.d, m.o);
        State st;
'''

JS_OLD = '''$("files").addEventListener("change", filesTitle);
'''
JS_NEW = '''// No calibration (plan Section 29.10): the empty calibration in force, also after a restart; the files stay.
$("clear").addEventListener("click", () => {
    if (unsaved() &&
        !confirm(`Put no calibration in force? The changes in ${unsavedName()} that no file holds are lost.`)) return;
    if (!send({action: "file", op: "clear"})) return;
    FILE_FIELDS.forEach(id => forget($(id)));  // the empty calibration's name, note and instruments replace them
});
$("files").addEventListener("change", filesTitle);
'''

CAL_CHECK_ANCHOR = '''        check_str("CAL-15: a file loaded, its equaliser with it, leaves filter.message as it was", filter_message(),
                  filter_before);
'''
CAL_CHECK_NEW = CAL_CHECK_ANCHOR + '''        // No calibration (plan Section 29.10): New's empty calibration, current.txt removed so that the next start
        // loads none, the file kept; then the file loaded again for the checks that follow
        const fs::path cur_txt = tmp_dir / "calibration" / "current.txt";
        check_bool("before No calibration: current.txt is there", fs::exists(cur_txt), true);
        handle_cal(R"({"type":"calibration","action":"file","op":"clear"})");
        check_panel("No calibration", "file", "no calibration in force", "ok", "null");
        check_bool("No calibration: no K_in", cal_k("input", 1, &tmpk), false);
        check_bool("No calibration: no curve on input 2", cal_csv_part("curve-1", &csv_c1), false);
        std::vector<FilterRow> eqr3;
        cal_eq_rows(1, &eqr3);
        check_num("No calibration: input 2's equaliser biquads", static_cast<double>(eqr3.size()), 0.0, 0.0);
        check_bool("No calibration: current.txt removed", fs::exists(cur_txt), false);
        check_bool("No calibration: the file kept", fs::exists(tmp_dir / "calibration" / "bench state 1.json"), true);
        check_str("No calibration: nothing unsaved", cal_state_text("unsaved"), "false");
        check_str("No calibration: no name", cal_state_text("name"), "");
        {
            yyjson_mut_doc* ld = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* arr = yyjson_mut_arr(ld);
            cal_files_listing(ld, arr);
            const std::string listing = json_text(ld, arr);
            yyjson_mut_doc_free(ld);
            check_bool("No calibration: the listing marks no file in force",
                       listing.find("\\"in_force\\":true") == std::string::npos &&
                           listing.find("\\"in_force\\":false") != std::string::npos,
                       true);
        }
        handle_cal(R"({"type":"calibration","action":"file","op":"clear"})");
        check_panel("No calibration without current.txt", "file", "no calibration in force", "ok", "null");
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"bench state 1"})");
        check_bool("loaded again after No calibration: K_in", cal_k("input", 1, &tmpk), true);
        check_bool("  current.txt written again", fs::exists(cur_txt), true);
'''

PRESET_CHECK_FN = '''// An empty calibration in a preset's paths: no calibration, as the Calibration page's No calibration (plan Section
// 29.10). The calibration folder is a temporary one for this check, so that no real current.txt is touched.
void check_no_calibration() {
    std::printf("an empty calibration in the paths: no calibration (plan Section 29.10)\\n");
    const std::filesystem::path dir = std::filesystem::temp_directory_path() / "scm_preset_cal_check";
    std::error_code ec;
    std::filesystem::remove_all(dir, ec);
    std::filesystem::create_directories(dir, ec);
    calibration_set_folder_for_check(fs_text(dir));
    {
        std::ofstream os(dir / "current.txt", std::ios::binary);
        os << "bench";
    }
    std::vector<PresetLine> lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{
        "paths":{"calibration":""}}})");
    report(has_line(lines, "set", "Paths: no calibration"), "an empty calibration: no calibration (1 = said so)",
           has_line(lines, "set", "Paths: no calibration") ? "1" : "0", "1");
    report(!std::filesystem::exists(dir / "current.txt"), "  current.txt removed (1 = yes)",
           std::filesystem::exists(dir / "current.txt") ? "0" : "1", "1");
    check_text("  the calibration's message", field("/calibration/message"), "\\"no calibration in force\\"");
    calibration_set_folder_for_check("");
    std::filesystem::remove_all(dir, ec);
}
int main() {
'''

PAGE_CHECK_ANCHOR = '''    check("CAL-24: files again: Load and Delete enabled (1 = yes)",
          !getById("cal-load").disabled && !getById("cal-delete").disabled ? 1 : 0, 1, 0);
'''
PAGE_CHECK_NEW = PAGE_CHECK_ANCHOR + '''    // No calibration (plan Section 29.10): the file operation clear, asked first only while work no file holds would be
    // lost; the note typed above is such work until the button forgets it
    page.confirms.length = 0;
    page.answer = false;
    n0 = page.sent.length;
    getById("cal-clear").fire("click");
    check(`No calibration, the note unsaved, declined: asks and sends nothing ("${page.confirms[0]}") (1 = yes)`,
          page.confirms.length === 1 && page.sent.length === n0 &&
          page.confirms[0] === "Put no calibration in force? The changes in the calibration bench that no file holds are lost." ? 1 : 0,
          1, 0);
    page.answer = true;
    getById("cal-clear").fire("click");
    check(`  accepted: sends the operation clear (${JSON.stringify(last())}) (1 = yes)`,
          page.sent.length === n0 + 1 && last().action === "file" && last().op === "clear" ? 1 : 0, 1, 0);
    deliver(state(CAL));
    page.confirms.length = 0;
    n0 = page.sent.length;
    getById("cal-clear").fire("click");
    check("No calibration, nothing unsaved: asks nothing and is sent (questions x 10 + messages)",
          page.confirms.length * 10 + (page.sent.length - n0), 1, 0);
'''

FILES_OLD_Q = ('            " It is the calibration in force: it stays in force, marked not saved, until another is loaded." : "";\n')
FILES_NEW_Q = ('            " It is the calibration in force: it stays in force, marked not saved, until another is loaded or No " +\n'
               '            "calibration is pressed on the Calibration page." : "";\n')

EDITS = {
    "gateway/src/calibration.cpp": [
        ('    if (op == "save") {\n', CLEAR_OP),
        ('if (op == "new" || op == "save" || op == "load") g_unsaved = false;',
         'if (op == "new" || op == "save" || op == "load" || op == "clear") g_unsaved = false;'),
        ('"the file operation must be new, save, load, delete or settings"',
         '"the file operation must be new, save, load, delete, clear or settings"'),
    ],
    "gateway/src/preset.cpp": [(PRESET_OLD, PRESET_NEW)],
    "frontend/web/calibration.html": [
        ('<button id="cal-delete" type="button">Delete</button>\n',
         '<button id="cal-delete" type="button">Delete</button>\n'
         '                <button id="cal-clear" type="button">No calibration</button>\n'),
        ("Load puts the one chosen in the list in force, Delete removes it, and New starts an empty one.",
         "Load puts the one chosen in the list in force and Delete removes it. New starts an empty one to be saved, "
         "until the next start, which loads the file last saved or loaded; No calibration puts none in force, also "
         "after a restart, and leaves the files as they are."),
        ("New, Load and removing a curve (×) ask first", "New, No calibration, Load and removing a curve (×) ask first"),
    ],
    "frontend/web/calibration.js": [(JS_OLD, JS_NEW)],
    "frontend/web/files.js": [(FILES_OLD_Q, FILES_NEW_Q)],
    "frontend/web/files.html": [
        ("a calibration in force stays in force, marked not saved, until another is loaded.",
         "a calibration in force stays in force, marked not saved, until another is loaded or No calibration is "
         "pressed on the Calibration page."),
    ],
    "gateway/checks/calibration_check.cpp": [
        (CAL_CHECK_ANCHOR, CAL_CHECK_NEW),
        ('"refused: the file operation must be new, save, load, delete or settings", "null"},',
         '"refused: the file operation must be new, save, load, delete, clear or settings", "null"},'),
        ('"refused: the file operation must be new, save, load, delete or settings", "error", "null");',
         '"refused: the file operation must be new, save, load, delete, clear or settings", "error", "null");'),
    ],
    "gateway/checks/preset_check.cpp": [
        ('#include "preset.h"\n', '#include "calibration.h"\n#include "preset.h"\n'),
        ("int main() {\n", PRESET_CHECK_FN),
        ("    check_preset_size();\n", "    check_preset_size();\n    check_no_calibration();\n"),
    ],
    "frontend/checks/calibration_page_check.js": [(PAGE_CHECK_ANCHOR, PAGE_CHECK_NEW)],
    "frontend/checks/files_page_check.js": [
        ("marked not saved, until another is loaded\\.$/",
         "marked not saved, until another is loaded or No calibration is pressed on the Calibration page\\.$/"),
    ],
}


def main():
    out = {}
    for rel, edits in EDITS.items():
        p = ROOT / rel
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        changed = 0
        for old, new in edits:
            if new in text and (old not in new or text.count(new) == 1 and text.count(old) == text.count(new)):
                continue  # already applied
            n = text.count(old)
            if n != 1:
                raise SystemExit(f"{rel}: anchor found {n} times: {old[:70]!r}")
            text = text.replace(old, new)
            changed += 1
        out[rel] = (p, crlf, text, changed)
    for rel, (p, crlf, text, changed) in out.items():
        if changed:
            p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(f"{rel}: {changed} edit(s)")


if __name__ == "__main__":
    main()
