"""Usability review 1.7: a recording never overwrites an earlier one of the same name, the name field is cleared once a
recording starts, and a WAV older than its recording is exported again. Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("scm_client/recordings.py", [
    ('''        folder = Path(c["dir"])
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self._say(f"The folder cannot be made: {e}", "error")
            return None
        args = [''',
     '''        folder = Path(c["dir"])
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self._say(f"The folder cannot be made: {e}", "error")
            return None
        if self.name_taken(folder, name):  # the recorder opens its files for writing: never over an earlier recording
            self._say(f"A recording named {name} is already in {folder}; choose another name, or leave the name "
                      "empty for the date and time.", "error")
            return None
        args = ['''),
    ('''    def start(self, name=""):''',
     '''    def name_taken(self, folder, name):
        """True if a recording of this name is in the folder (any of its stream files, sidecars, WAVs or its log) or is
        starting now."""
        if name in self.starting.values() or (folder / f"{name}.log").exists():
            return True
        return any((folder / f"{name}_{stream}.{ext}").exists()
                   for stream in ("input", "output") for ext in ("f32", "blocks", "json", "wav"))

    def start(self, name=""):'''),
])

patch("scm_client/filesweb.py", [
    ('''            out = side.with_name(meta["files"]["samples"]).with_suffix(".wav")
            if not out.exists():''',
     '''            out = side.with_name(meta["files"]["samples"]).with_suffix(".wav")
            # a WAV older than the recording's sidecar belongs to an earlier recording of the same name: export again
            if not out.exists() or out.stat().st_mtime < side.stat().st_mtime:'''),
])

patch("web/record.js", [
    ('''    $r("rec-start").addEventListener("click", () =>
        send(Object.assign(settings(), {action: "start", name: $r("rec-name").value.trim()})));''',
     '''    // The name is cleared once the gateway says the recording starts, so that the next one does not reuse it.
    let startedName = null;
    $r("rec-start").addEventListener("click", () => {
        startedName = $r("rec-name").value.trim();
        send(Object.assign(settings(), {action: "start", name: startedName}));
    });'''),
    ('''            if (m.type === "state" && m.record) showRecord(m.record);''',
     '''            if (m.type === "state" && m.record) {
                showRecord(m.record);
                if (startedName && (m.record.message || "").startsWith(`Starting ${startedName} `)) {
                    if (document.activeElement !== $r("rec-name")) $r("rec-name").value = "";
                    startedName = null;
                }
            }'''),
])
