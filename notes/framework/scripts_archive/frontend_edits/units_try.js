// A one-off try of frontend/web/units.js in Node with stand-in elements: the units offered, the dBV, dBu and SPL
// offsets and factors against hand values, the choice kept per page. Run: node units_try.js <path to units.js>
const fs = require("fs"), vm = require("vm");
const store = {};
const sel = {after(){}, addEventListener(t, f){ this.f = f; }, replaceChildren(...o){ this.opts = o.map(x => x.value); }, value: "fs", title: ""};
const sandbox = {console, Math, JSON, location: {pathname: "/meters"}, localStorage: {getItem: k => store[k] ?? null, setItem: (k, v) => store[k] = v},
  document: {createElement: () => ({setAttribute(){}, hidden: true})}, Option: function(l, v){ this.label = l; this.value = v; }};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8") + "\nthis.CU = CalUnits;", sandbox);
const CU = sandbox.CU;
CU.attach(sel, {kinds: ["input"]});
console.log("offered before:", CU.offered(), "system", CU.system());
CU.update({calibration: {name: "t", volume_ok: false, volume_message: "Windows' volume differs", inputs: [{channel: 0, k_v_per_fs: 2, fs_spl_db: 120}, {channel: 1, k_v_per_fs: null, fs_spl_db: null}], outputs: [{channel: 0, k_v_per_fs: 1.5}]}});
console.log("offered:", CU.offered(), "options", sel.opts);
sel.value = "dbv"; sel.f();
console.log("dbv offset ch0", CU.offset(0), "expect", 20*Math.log10(2/Math.SQRT2), "ch1", CU.offset(1), CU.levelUnit(1), CU.linearUnit(0));
sel.value = "dbu"; sel.f();
console.log("dbu offset ch0", CU.offset(0), "expect", 20*Math.log10(2/Math.SQRT2) + 2.2185, "DBU", CU.DBU);
sel.value = "spl"; sel.f();
console.log("Pa per FS ch0", CU.factor(0), "expect 28.284; FS sine p_rms", CU.factor(0) / Math.SQRT2, "unit", CU.levelUnit(0), CU.linearUnit(0), "out", CU.factor(0, "output"));
console.log("stored", store, "describe:", CU.describe());
console.log("generator: dBu level 0 on out0 -> dBFS", CU.dbfsFromLevel(0, 0, "output", "dbu"), "expect", -(20*Math.log10(1.5/Math.SQRT2) + 2.2185));
