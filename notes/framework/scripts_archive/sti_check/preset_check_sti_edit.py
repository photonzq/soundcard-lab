# Adds the preset check of the STI's levels settings (plan Section 106.10) to gateway/checks/preset_check.cpp.
# Run with that file's path as the argument.
import sys

p = sys.argv[1]
s = open(p, encoding='utf-8').read()

func = r'''// The STI's levels settings within the FRA's section (plan Section 106.10): saved without the measured levels and the
// recording's name, loaded back as one "sti" message, a refused value reported and the others set.
void check_sti_levels() {
    std::printf("the STI's levels in the FRA's section (plan Section 106.10)\n");
    send(R"({"type":"sti","action":"settings","measure_s":20,"speech":{"source":"typed","dba":65,
             "typed_db":[60,61,62,55,49,43,null]},"noise":{"source":"file","file":"room.wav","file_channel":"2",
             "typed_db":[40,35,30,25,20,15,10]}})");
    const std::string text = preset_text("sti", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("a saved preset holds the STI's measuring time and sources",
               jfield(r, "/sections/fra/sti/measure_s") + " " + jfield(r, "/sections/fra/sti/speech/source") + " " +
                   jfield(r, "/sections/fra/sti/noise/source"),
               "20.0 \"typed\" \"file\"");
    check_text("  the typed speech levels, a band left empty as null", jfield(r, "/sections/fra/sti/speech/typed_db"),
               "[60.0,61.0,62.0,55.0,49.0,43.0,null]");
    check_text("  the curve's level and the file's channel",
               jfield(r, "/sections/fra/sti/speech/dba") + " " + jfield(r, "/sections/fra/sti/noise/file_channel"),
               "65.0 \"2\"");
    check_text("  the recording's name left out (a file)", jfield(r, "/sections/fra/sti/noise/file"), "null");
    check_text("  the measured levels and the status left out",
               jfield(r, "/sections/fra/sti/noise/measured_dbfs") + " " + jfield(r, "/sections/fra/sti/status"),
               "null null");
    if (d) yyjson_doc_free(d);
    send(R"({"type":"sti","action":"settings","measure_s":5,"speech":{"source":"curve","dba":60}})");
    std::vector<PresetLine> lines = load_text(text, {"fra"});
    check_text("loading the FRA's section brings the STI's back: time, speech source and level",
               field("/sti/measure_s") + " " + field("/sti/speech/source") + " " + field("/sti/speech/dba"),
               "20.0 \"typed\" 65.0");
    check_text("  the recording's name kept as it was", field("/sti/noise/file"), "\"room.wav\"");
    report(count_kind(lines, "skipped") == 0, "  nothing skipped (skipped lines)",
           std::to_string(count_kind(lines, "skipped")), "0");
    lines = load_text(R"({"format":"soundcard-preset","version":1,"sections":{"fra":{"sti":{
        "speech":{"source":"curve","dba":200},"noise":{"file":"other.wav","bogus":1}}}}})");
    report(has_line(lines, "skipped", "the STI's levels: speech level refused: 20 to 120 dB(A)"),
           "a level the gateway refuses: reported (1 = said so)",
           has_line(lines, "skipped", "speech level refused") ? "1" : "0", "1");
    check_text("  the others set (the speech source), the refused one left (dB(A))",
               field("/sti/speech/source") + " " + field("/sti/speech/dba"), "\"curve\" 65.0");
    report(has_line(lines, "note", "the STI's noise recording is a file"),
           "  a recording's name: a note to pick it in the dialog (1 = said so)",
           has_line(lines, "note", "noise recording is a file") ? "1" : "0", "1");
    check_text("  and the name not set", field("/sti/noise/file"), "\"room.wav\"");
    report(has_line(lines, "skipped", "FRA: the field \"bogus\" of sti.noise is not one this program knows"),
           "  an unknown field of sti.noise named (1 = said so)",
           has_line(lines, "skipped", "\"bogus\" of sti.noise") ? "1" : "0", "1");
}

}  // namespace

int main() {'''

old = '''}

}  // namespace

int main() {'''
assert s.count(old) == 1
s = s.replace(old, '}\n\n' + func, 1)

old = '''    check_format_document();
    gw_unlock();'''
assert s.count(old) == 1
s = s.replace(old, '''    check_format_document();
    check_sti_levels();
    gw_unlock();''')

open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('ok')
