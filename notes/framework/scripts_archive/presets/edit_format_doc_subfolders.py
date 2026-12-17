# preset_file_format.md after subfolders of the data folder were allowed (framework_plan.md, Section 86.18): the
# introduction names rec_data_file, and the examples of Section 5.5 take their table and played file from subfolders
# (files/, speech/) named with forward slashes. Section 5.3 itself was rewritten in the editor. Run in notes/framework.
p = "preset_file_format.md"
t = open(p, encoding="utf-8", newline="").read()
reps = [
    ('`gateway/src/record_files.cpp` and `table_load` in `gateway/src/generator.cpp` for a table read from a file, and\n'
     '`stream_resolve` in `gateway/src/generator.cpp` for a file played from disk.',
     '`gateway/src/record_files.cpp` with `rec_data_file` for a name relative to the data folder, `table_load` in\n'
     '`gateway/src/generator.cpp` for a table read from a file, and `stream_resolve` in the same file for a file played\n'
     'from disk.'),
    ('A file for Windows that switches to a project folder, takes that folder\'s calibration and impedance set, loads a\n'
     'recorded tone as Source 1\'s table and a speech file as Source 2\'s player, and starts both on output 1 at the end of\n'
     'the load (when "Start the outputs as saved" is ticked):',
     'A file for Windows that switches to a project folder, takes that folder\'s calibration and impedance set, loads a\n'
     'recorded tone from its subfolder `files` as Source 1\'s table and a speech file from its subfolder `speech` as\n'
     'Source 2\'s player, and starts both on output 1 at the end of the load (when "Start the outputs as saved" is ticked):'),
    ('"tables": {"Source 1": {"file": "tone_1k.wav", "channel": 1, "rate_mode": "resample", "normalize": true}},\n'
     '      "playback": {"Source 2": {"file": "speech_en.wav", "channel": "mix", "loop": true}}',
     '"tables": {"Source 1": {"file": "files/tone_1k.wav", "channel": 1, "rate_mode": "resample", "normalize": true}},\n'
     '      "playback": {"Source 2": {"file": "speech/english.wav", "channel": "mix", "loop": true}}'),
    ('"playback": {"Source 2": {"file": "speech_en.wav", "channel": 1, "loop": true}}',
     '"playback": {"Source 2": {"file": "speech/english.wav", "channel": 1, "loop": true}}'),
    ('The same on Linux differs only in the folder; and a file meant for both systems names its folder from the home\n'
     'folder, which works on each:',
     'The same on Linux differs only in the folder; and a file meant for both systems names its folder from the home\n'
     'folder, and its files with forward slashes, which work on each:'),
]
for a, b in reps:
    a2 = a.replace("\n", "\r\n") if "\r\n" in t else a
    b2 = b.replace("\n", "\r\n") if "\r\n" in t else b
    assert t.count(a2) == 1, a[:60]
    t = t.replace(a2, b2)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
