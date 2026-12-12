// How long V8 (Node's, the engine of Chrome and Edge) takes to compile the pages' scripts as they are and with their
// comments and indentation taken out (framework_plan.md, the section on optimising the release package). Each script
// is compiled 20 times as a vm.Script, each time with a different last line so that V8's compilation cache does not
// return the previous result; the median of the 20 totals is printed. The stripped scripts are those that
// web_release_numbers.py writes to its temporary folder, given as the second argument.
//
//     node web_parse_time.js <frontend/web folder> <folder of the stripped scripts>
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const [webDir, strippedDir] = process.argv.slice(2);
const names = fs.readdirSync(webDir).filter(f => f.endsWith(".js")).sort();
const load = dir => names.map(n => fs.readFileSync(path.join(dir, n), "utf8"));
const sets = {"as they are": load(webDir), "stripped": load(strippedDir)};
let salt = 0;
for (const [label, srcs] of Object.entries(sets)) {
    const totals = [];
    for (let r = 0; r < 20; r++) {
        const t0 = process.hrtime.bigint();
        for (const s of srcs) new vm.Script(s + `\n//${salt++}`);
        totals.push(Number(process.hrtime.bigint() - t0) / 1e6);
    }
    totals.sort((a, b) => a - b);
    const kib = srcs.reduce((a, s) => a + Buffer.byteLength(s), 0) / 1024;
    console.log(`${label}: ${names.length} scripts, ${kib.toFixed(1)} KiB, compiled in ${totals[10].toFixed(2)} ms ` +
                `(median of 20; least ${totals[0].toFixed(2)}, most ${totals[19].toFixed(2)})`);
}
