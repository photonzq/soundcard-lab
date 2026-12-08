"""Usability review 1.5, the page: the controller's state when it does not start (present value outside the limits),
its own reply line, limits reset when the actuator changes, the amplitude fields capped at 1 FS peak. Argument: the
web folder."""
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


patch("lockin.html", [
    ('''                <p id="li-c-read" class="small value"></p>''',
     '''                <p id="li-c-read" class="small value"></p>
                <p id="li-c-msg" class="small"></p>'''),
    ('''                    <input id="li-c-min" type="number" step="any" value="0">''',
     '''                    <input id="li-c-min" type="number" step="any" min="0" max="1" value="0">'''),
    ('''                    <input id="li-c-max" type="number" step="any" value="0.5">''',
     '''                    <input id="li-c-max" type="number" step="any" min="0" max="1" value="0.5">'''),
])

patch("lockin.js", [
    ('''const ACT_UNITS = {amplitude: "FS peak", phase: "rad", frequency: "Hz"};''',
     '''const ACT_UNITS = {amplitude: "FS peak", phase: "rad", frequency: "Hz"};
// Limits offered when the actuator changes, and the fields' bounds: an amplitude never above 1 FS peak (the engine
// refuses more), a phase within a turn either side, a frequency within the audio band.
const ACT_LIMITS = {amplitude: [0, 0.5, 0, 1], phase: [-Math.PI, Math.PI, -2 * Math.PI, 2 * Math.PI],
                    frequency: [20, 20000, 1, 24000]};

function actuatorLimits() {
    const [lo, hi, min, max] = ACT_LIMITS[$("li-c-act").value];
    for (const id of ["li-c-min", "li-c-max"]) { $(id).min = min; $(id).max = max; }
    $("li-c-min").value = +lo.toFixed(4);
    $("li-c-max").value = +hi.toFixed(4);
}'''),
    ('''    const [txt, cls] = c.no_tone ? ["no tone to act on", "status-error"] : c.held ? ["held: no valid fast output",''',
     '''    if (c.outside) {  // not started: clamping to the limits would step the output, so the engine does not act
        tag.textContent = "not started: the tone's present value lies outside the limits";
        tag.className = "status-error";
        cr.append(tag, htmlSpan(`; ${c.actuator} now ${fsci(c.output)} ${ACT_UNITS[c.actuator]}, limits ` +
                  `${fsci(c.out_min)} to ${fsci(c.out_max)}; widen them or change the tone, then Set`));
        return;
    }
    const [txt, cls] = c.no_tone ? ["no tone to act on", "status-error"] : c.held ? ["held: no valid fast output",'''),
    ('''["li-f-ref", "li-c-q", "li-c-act"].forEach(id => $(id).addEventListener("change", fbFields));''',
     '''["li-f-ref", "li-c-q", "li-c-act"].forEach(id => $(id).addEventListener("change", fbFields));
$("li-c-act").addEventListener("change", actuatorLimits);  // limits of the new actuator, not the old one's numbers'''),
])
