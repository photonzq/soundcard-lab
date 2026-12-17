# interfaces.md after the user's files of the data folder (framework_plan.md, Section 86.18): the Generator's file list
# names subfolder files, and Section 8.2 gains a bullet Your files with the list, download, Delete and Upload routes.
# Run in notes/framework.
p = "interfaces.md"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
reps = [
    ("- `GET /api/generator/files` lists `.wav`/`.rf64`, `.csv`/`.txt`, and recording stream sidecars (`.json` + `.f32`) in the active recordings/data folder.",
     "- `GET /api/generator/files` lists `.wav`/`.rf64`, `.csv`/`.txt`, and recording stream sidecars (`.json` + `.f32`) in the active recordings/data folder, and the `.wav`/`.rf64` and `.csv`/`.txt` files of its subfolders that are not the program's own, by their name relative to it (`files/speech.wav`; plan Section 86.18). The table route's `folder` mode and a source's `stream_file` take such a name (`rec_data_file`: folders joined by `/` or `\\`, each of ASCII letters, digits, spaces, dots, hyphens and underscores, the path staying inside the data folder)."),
    ("- **Presets** lie in the folder's `presets/`, and each saved snapshot holds its own `preset.json`; the page lists the",
     "- **Your files** lie in the data folder's subfolders that are not the program's own (`snapshots`, `presets`," + nl +
     "  `calibration`, `impedance_sets`, `lockin_history`, `meters_log`). The page lists them under Your files by their name" + nl +
     "  relative to the data folder (`GET /api/data/files`: `{folder, items: [{file, bytes, mtime}]}`, `mtime` in seconds since" + nl +
     "  1970, sorted by name, up to 8 folders deep and 5000 files), with a download (`GET /api/data/file/REL`) and Delete (the" + nl +
     "  `files` message's action `delete_file` with `name`, answered on the folder's line: \"Deleted REL.\" or the reason)." + nl +
     "  **Upload** sends each file chosen as the body of `POST /api/data/upload?dir=SUB&name=NAME[&replace=1]`: the file is" + nl +
     "  written as `SUB/NAME` (`files` when `dir` is empty; the folders made as needed), its name kept to ASCII letters," + nl +
     "  digits, spaces, dots, hyphens and underscores (any other character an underscore), as `NAME.part` first and renamed" + nl +
     "  once whole. It takes WAV, RF64, CSV and text files; a `.json` file goes to `presets/` and only when it is a preset." + nl +
     "  The answer is `{ok, message, file, bytes}`, status 200; 409 with `exists: true` when the file is there and `replace`" + nl +
     "  is not 1 (the page then asks and sends it again with `replace=1`); 400 for a kind, a folder (the program's own, `..`," + nl +
     "  another character) or a body that did not arrive whole; 507 when the disk lacks room for the body and 64 MiB." + nl +
     "- **Presets** lie in the folder's `presets/`, and each saved snapshot holds its own `preset.json`; the page lists the"),
]
for a, b in reps:
    assert t.count(a) == 1, a[:60]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(t)
print("ok")
