# Page checks of plan Section 126.7: in both source dialogs a duty of 0 or 100 % is refused with its reason and nothing
# is sent; a pulse width of 10 us at 1000 Hz shows a duty of 1 % that takes no typing and goes with its width and unit;
# 2000 us, longer than the 1 ms period, is refused; a triangle disables the width and takes its duty again; the main
# page's duty takes 0 to 100 as the Generator page's (page_logic_check.js, generator_page_check.js). Run from the
# repository root.
import pathlib

MAIN = '''// plan Section 126.7: the duty's ends refused with their reason, and a square set by its pulse width
elements["src-kind"].value = "wave";
fire("src-kind");
elements["src-shape"].value = "0";
elements["src-freq"].value = "1000";
const srcSets = () => sent.filter(m => m.type === "source").length;
check("the main page's duty takes 0 to 100 as the Generator page's (1 = yes)",
      /id="src-duty"[^>]*min="0" max="100"/.test(html) ? 1 : 0, 1, 0);
for (const v of ["0", "100"]) {
    elements["src-duty"].value = v;
    const n0 = srcSets();
    fire("src-start");
    check(`duty ${v} %: refused with its reason, nothing sent (1 = yes)`,
          srcSets() === n0 && elements["src-msg"].textContent.includes("between 0 and 100 %") ? 1 : 0, 1, 0);
}
elements["src-duty"].value = "0.0208";
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("duty 0.0208 %, below the old floor of 1 %: sent", srcm.duty, 0.000208, 1e-12);
elements["src-pwidth"].value = "10";
elements["src-punit"].value = "us";
fire("src-pwidth");
check("a width of 10 us at 1000 Hz: the duty field shows 1 % and takes no typing (1 = yes)",
      elements["src-duty"].value === "1" && elements["src-duty"].disabled === true ? 1 : 0, 1, 0);
fire("src-start");
srcm = sent.filter(m => m.type === "source").pop();
check("  sent with its width and unit (1 = 10 us)", srcm.pulse_width === 10 && srcm.pulse_unit === "us" ? 1 : 0, 1, 0);
elements["src-pwidth"].value = "2000";
let n1 = srcSets();
fire("src-start");
check("2000 us at 1000 Hz, a period of 1 ms: refused, nothing sent (1 = yes)",
      srcSets() === n1 && elements["src-msg"].textContent.includes("shorter than the period") ? 1 : 0, 1, 0);
elements["src-shape"].value = "1";
fire("src-shape");
check("a triangle: the width's fields disabled, the duty typed again (1 = yes)",
      elements["src-pwidth"].disabled === true && elements["src-punit"].disabled === true &&
      elements["src-duty"].disabled === false ? 1 : 0, 1, 0);
elements["src-pwidth"].value = "";
elements["src-shape"].value = "0";
fire("src-shape");
elements["src-duty"].value = "50";
elements["src-kind"].value = "multitone";
fire("src-kind");
'''

GEN = '''// ---- plan Section 126.7: the duty's ends refused with their reason; a square set by its pulse width ------------------
const kindWas = elements["d-kind"].value;
const sourceSets = () => sent.filter(m => m.type === "source").length;  // sentOf comes later
elements["d-kind"].value = "wave";
fire(elements["d-kind"], "change");
elements["d-shape"].value = "0";
elements["d-freq"].value = "1000";
for (const v of ["0", "100"]) {
    elements["d-duty"].value = v;
    const n0 = sourceSets();
    fire(elements["d-duty"], "change");
    check(`duty ${v} %: refused with its reason, nothing sent (1 = yes)`,
          sourceSets() === n0 && elements["d-msg"].textContent.includes("between 0 and 100 %") ? 1 : 0, 1, 0);
}
elements["d-duty"].value = "50";
elements["d-pwidth"].value = "10";
elements["d-punit"].value = "us";
fire(elements["d-pwidth"], "input");
check("a width of 10 us at 1000 Hz: the duty field shows 1 % and takes no typing (1 = yes)",
      elements["d-duty"].value === "1" && elements["d-duty"].disabled === true ? 1 : 0, 1, 0);
fire(elements["d-pwidth"], "change");
const pulseMsg = sent.filter(m => m.type === "source").pop();
check("  sent with its width and unit (1 = 10 us)", pulseMsg.pulse_width === 10 && pulseMsg.pulse_unit === "us" ? 1 : 0,
      1, 0);
elements["d-pwidth"].value = "2000";
const nWide = sourceSets();
fire(elements["d-pwidth"], "change");
check("2000 us at 1000 Hz, a period of 1 ms: refused, nothing sent (1 = yes)",
      sourceSets() === nWide && elements["d-msg"].textContent.includes("shorter than the period") ? 1 : 0, 1, 0);
elements["d-shape"].value = "1";
fire(elements["d-shape"], "change");
check("a triangle: the width's fields disabled, the duty typed again (1 = yes)",
      elements["d-pwidth"].disabled === true && elements["d-punit"].disabled === true &&
      elements["d-duty"].disabled === false ? 1 : 0, 1, 0);
elements["d-pwidth"].value = "";
elements["d-shape"].value = "0";
fire(elements["d-shape"], "change");
elements["d-kind"].value = kindWas;
fire(elements["d-kind"], "change");
'''

EDITS = {
    "frontend/checks/page_logic_check.js": [
        ('elements["src-signal"].value = "";\nelements["src-tones"].value = "700, 2100 3500";\n',
         'elements["src-signal"].value = "";\nelements["src-tones"].value = "700, 2100 3500";\n' + MAIN),
    ],
    "frontend/checks/generator_page_check.js": [
        ('check("and the dialog names the field (1 = yes)", /d-level|level/i.test(elements["d-msg"].textContent) ? 1 : 0, 1, 0);\n'
         'elements["d-level"].value = "-20";\n',
         'check("and the dialog names the field (1 = yes)", /d-level|level/i.test(elements["d-msg"].textContent) ? 1 : 0, 1, 0);\n'
         'elements["d-level"].value = "-20";\n' + GEN),
    ],
}
for name, pairs in EDITS.items():
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "written")
