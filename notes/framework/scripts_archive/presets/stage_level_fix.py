"""Stages the FRA page's level fix on its own, apart from the presets' work in the same files: frontend/web/fra.js and
frontend/checks/fra_page_check.js as HEAD has them plus only the fix's edits (a bound the level field has no attribute
for is no bound, not 0; the check of the level Run sends, and the stand-in inputs' type it needs). The blobs go into
the object store and the index (git hash-object -w, git update-index --cacheinfo); the working tree is not touched.
Each old text must occur once in HEAD's file. Run from the repository's root.

Run:  python stage_level_fix.py
"""
import subprocess

FRA_EDITS = [
    ("""const levelFields = [
    {name: "level", fsText: "Stimulus peak", text: "Stimulus level"},
].map(field => {
    const input = el(field.name);
    const f = {...field, input, label: document.querySelector(`label[for="fra-${field.name}"]`), offset: 0,
               unit: "dBFS", fsShown: field.fsText, dbfs: Number(input.value), min: Number(input.min),
               max: Number(input.max),
               step: input.getAttribute("step")};""",
     """// A field's bound in dBFS: a limit the field has no attribute for is no limit, not 0 (Number("") is 0, which held
// every level at 0 dBFS once the field lost its minimum; plan Section 86.15).
const bound = (text, none) => (text === "" || text === null || text === undefined || !Number.isFinite(Number(text)) ?
    none : Number(text));
const levelFields = [
    {name: "level", fsText: "Stimulus peak", text: "Stimulus level"},
].map(field => {
    const input = el(field.name);
    const f = {...field, input, label: document.querySelector(`label[for="fra-${field.name}"]`), offset: 0,
               unit: "dBFS", fsShown: field.fsText, dbfs: Number(input.value), min: bound(input.min, -Infinity),
               max: bound(input.max, Infinity),
               step: input.getAttribute("step")};"""),
    ("""        const onGrid = f.step === "any" || shown === null ||
            Number.isInteger(Math.round(1e6 * (shown - f.min) / Number(f.step)) / 1e6);
        if (f.label) f.label.textContent = (fs ? fsText : f.text) + " (" + o.unit + ")";  // the Units bubble says what
        f.input.min = fs ? f.min : Math.floor(100 * (f.min + o.db)) / 100;
        f.input.max = fs ? f.max : Math.ceil(100 * (f.max + o.db)) / 100;""",
     """        // (the steps count from the minimum, or from 0 without one, as the browser counts them)
        const onGrid = f.step === "any" || shown === null ||
            Number.isInteger(Math.round(1e6 * (shown - (Number.isFinite(f.min) ? f.min : 0)) / Number(f.step)) / 1e6);
        if (f.label) f.label.textContent = (fs ? fsText : f.text) + " (" + o.unit + ")";  // the Units bubble says what
        f.input.min = !Number.isFinite(f.min) ? "" : fs ? f.min : Math.floor(100 * (f.min + o.db)) / 100;
        f.input.max = !Number.isFinite(f.max) ? "" : fs ? f.max : Math.ceil(100 * (f.max + o.db)) / 100;"""),
]

LEVEL_BLOCK = """    // ---- the stimulus level as set ------------------------------------------------------------------------------------
    // The level field has no minimum (47d10baa removed it): a level below 0 dBFS must go out as it is, not held at 0 dBFS
    // by a missing minimum read as 0.
    console.log("the stimulus level as set");
    {
        const sock = sockets[sockets.length - 1];
        const n2 = sock.sent.length;
        vm.runInContext("pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}", sandbox);
        $("method").value = "stepped";
        $("mode").value = "single";
        deliver(stateMsg());
        $("level").value = "-24";
        $("level").dispatch("input");
        $("start").click();
        const startMsg = sock.sent.slice(n2).find(q => q.type === "fra" && q.action === "start");
        check("Run sends the level as set, -24 dBFS, not 0 (dBFS)", startMsg ? startMsg.dbfs : NaN, -24, 1e-9);
        check("  and the field keeps no minimum (1 = none)", $("level").min === "" || $("level").min === undefined ? 1 : 0,
              1, 0);
    }

"""
CHECK_EDITS = [
    ("""    if (m[1] === "input" && a.type === "checkbox") props.checked = a.checked !== undefined;""",
     """    if (typeof a.type === "string") props.type = a.type;  // as a browser gives every input (the setup's boxes, 86.14)
    if (m[1] === "input" && a.type === "checkbox") props.checked = a.checked !== undefined;"""),
    ("""    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exitCode = failed.length ? 1 : 0;
})();""",
     LEVEL_BLOCK + """    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exitCode = failed.length ? 1 : 0;
})();"""),
]


def git(*args, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, check=True)
    return r.stdout


def stage(path, edits):
    text = git("show", "HEAD:" + path).decode("utf-8")
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{path}: {n} matches for {old[:60]!r}")
        text = text.replace(old, new)
    sha = git("hash-object", "-w", "--stdin", "--path=" + path, data=text.encode("utf-8")).decode().strip()
    subprocess.run(["git", "update-index", "--cacheinfo", "100644," + sha + "," + path], check=True)
    print("staged", path, sha)


stage("frontend/web/fra.js", FRA_EDITS)
stage("frontend/checks/fra_page_check.js", CHECK_EDITS)
