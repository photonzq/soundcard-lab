// Builds a test page for the Linux glyph check: every non-ASCII character the pages use, in the text font, in the
// value cells' monospaced font and (the icons) in the icon font; and real formulas from the pages (an equation of the
// impedance page with its underbrace, the Measurements and Lock-in bubbles). Usage: node make_glyph_page.js <web dir>
// <code point file> <out html> <stylesheet url>
const fs = require("fs"), path = require("path");
const [web, cpFile, out, css] = process.argv.slice(2);
const cps = fs.readFileSync(cpFile, "utf8").split(/\s+/).filter(Boolean).map(h => parseInt(h, 16));
const icons = cps.filter(c => c >= 0xE000 && c <= 0xF8FF), text = cps.filter(c => !(c >= 0xE000 && c <= 0xF8FF));
const show = c => [0xA0, 0x2003, 0x2007, 0x2009].includes(c) ? `[${String.fromCodePoint(c)}]` : String.fromCodePoint(c);
const vm = require("vm"), box = {};
vm.runInNewContext(fs.readFileSync(path.join(web, "impedance_equations.js"), "utf8") + "\nthis.M = IMPEDANCE_MATH;", box);
const eq = box.M.equations.series.find(e => e.includes("⏟")) || box.M.equations.series[0];
const pop = (file, id) => {
    const h = fs.readFileSync(path.join(web, file), "utf8");
    const m = new RegExp(`id="${id}"[^>]*>([\\s\\S]*?)</(span|div)>\\s*(?:</h2>|<span|</summary>|</div>)`).exec(h);
    return m ? m[1] : `(${id} not found)`;
};
const page = `<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="${css}"></head>
<body style="padding: 10px; width: 1180px">
<p><b>Text font</b> (Selawik, then the system's):<br>${text.map(show).join(" ")}</p>
<table class="counters"><tr><td><b>Value cells</b> (monospaced):</td><td class="num" style="white-space: normal">${text.map(show).join(" ")}</td></tr></table>
<p><b>Icons</b> (the page's icon font): <span style="font-family: var(--icons); font-size: 20px">${icons.map(c => String.fromCodePoint(c)).join(" ")}</span></p>
<p><b>Impedance equation:</b></p><div style="font-size: 16px">${eq}</div>
<p><b>Measurements bubble:</b></p><div style="font-size: 14px">${pop("index.html", "m-spec-help").slice(0, 6000)}</div>
<p><b>Lock-in bubble:</b></p><div style="font-size: 14px">${pop("lockin.html", "li-demod-help").slice(0, 5000)}</div>
</body></html>`;
fs.writeFileSync(out, page);
console.log(`${text.length} characters, ${icons.length} icons, equation ${eq.length} chars`);
