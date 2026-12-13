"""The Filters page check's part of the coefficient import (plan Section 63), after page_checks_coeff_import.py: the
stand-in elements can hold children (the editor fills the panel's grid), and checks of the panel Imported
coefficients: the input's rate for a new import, taps typed and sent, the fields disabled while it is off, another
form, Apply, and Revert to an applied filter that has an imported part. Run once from the repository's root."""
from pathlib import Path


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("frontend/checks/filters_page_check.js", [
    ("""        className: "", title: "", style: {}, dataset: {}, options: [], offsetParent: {},
        setAttribute() {},""",
     """        className: "", title: "", style: {}, dataset: {}, options: [], offsetParent: {}, children: [],
        append(...xs) { this.children.push(...xs); },
        replaceChildren(...xs) { this.children = xs; },
        setAttribute() {},"""),
    ("""    const el = element("", {tagName: tag.toUpperCase(), children: [],
        append(...xs) { this.children.push(...xs); },
        replaceChildren(...xs) { this.children = xs; },
        addEventListener""",
     """    const el = element("", {tagName: tag.toUpperCase(),
        addEventListener"""),
    ("""elements["f-lowpass-type"].value = "butterworth";
fire("f-lowpass-type", "change");

console.log(failed.length""",
     """elements["f-lowpass-type"].value = "butterworth";
fire("f-lowpass-type", "change");

// The imported coefficients (interfaces.md, Section 32): the editor's fields in the panel, sent with the sides.
console.log("imported coefficients");
m = last("preview");
check("while the panel is off the preview carries imported: {on: false} (1 = yes)",
      m.imported && m.imported.on === false && Object.keys(m.imported).length === 1 ? 1 : 0, 1, 0);
check("its fields are disabled while it is off (1 = yes)",
      elements["f-co-form"].disabled && elements["f-co-fir"].disabled && elements["f-co-gain"].disabled ? 1 : 0, 1, 0);
elements["f-co-on"].checked = true;
fire("f-co-on", "change");
m = last("preview");
check("ticked: enabled, and the preview carries one tap of 1 designed at the input's rate, 48 kHz (1 = yes)",
      !elements["f-co-fir"].disabled && m.imported.on && m.imported.form === "fir" && m.imported.fir.join() === "1" &&
          m.imported.fs_hz === 48000 && m.imported.gain === 1 ? 1 : 0, 1, 0);
elements["f-co-fir"].value = "b = [0.25 0.5 0.25];";
fire("f-co-fir", "input");
m = last("preview");
check("taps typed as MATLAB writes them are sent: 0.25, 0.5, 0.25 (1 = yes)",
      m.imported.fir.join() === "0.25,0.5,0.25" ? 1 : 0, 1, 0);
elements["f-co-gain"].value = "0.5 4";
fire("f-co-gain", "input");
check("a gain of several numbers is their product, 2 (1 = yes)", last("preview").imported.gain === 2 ? 1 : 0, 1, 0);
elements["f-co-form"].value = "sos";
fire("f-co-form", "change");
m = last("preview");
check("another form: a box for the sections, the taps dropped from what is sent (1 = yes)",
      elements["f-co-sos"] && m.imported.form === "sos" && !("fir" in m.imported) ? 1 : 0, 1, 0);
elements["f-co-sos"].value = "1, 2, 1, 1, -0.5, 0.25";
fire("f-co-sos", "input");
fire("f-apply", "click");
m = last("apply");
check("Apply sends the sections with the sides (1 = yes)",
      m && m.imported.on && m.imported.sos.length === 1 && m.imported.sos[0].join() === "1,2,1,1,-0.5,0.25" &&
          m.highpass.on ? 1 : 0, 1, 0);
const st = stateMsg();
st.filter.channels = {0: {summary: "imported FIR, 2 taps", cfg: {highpass: {on: false}, lowpass: {on: false},
    imported: {on: true, form: "fir", fs_hz: 48000, gain: 3, label: "lp.csv", fir: [1, -2]}}}};
deliver(st);
fire("f-revert", "click");
m = last("preview");
check("Revert to an applied filter with an imported part: ticked, its taps in the box and sent (1 = yes)",
      elements["f-co-on"].checked && elements["f-co-fir"].value === "1\\n-2" && elements["f-co-gain"].value === "3" &&
          m.imported.fir.join() === "1,-2" && m.imported.label === "lp.csv" ? 1 : 0, 1, 0);
const html2 = fs.readFileSync(path.join(WEB, "filters.html"), "utf8");
check("filters.html loads coeffparse.js before filters.js (1 = yes)",
      html2.indexOf("/static/coeffparse.js") > 0 && html2.indexOf("/static/coeffparse.js") < html2.indexOf("/static/filters.js")
          ? 1 : 0, 1, 0);

console.log(failed.length"""),
])
