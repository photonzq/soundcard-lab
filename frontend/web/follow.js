// Forms the gateway keeps for every page (framework_plan.md, Section 86.14; interfaces.md, Section 8.3): the FRA page's
// setup, the Sweeps page's setup, the main page's spectrum views and the Meters page's layout. A page sends what
// changed and takes the gateway's values at each state. Two races lost an edit there (race_audit.md, RACE-13 and
// RACE-14): a value typed while a state arrived was counted as sent and never sent, and a state the gateway built before
// it read a change put the old value back into the field, which the next change of another field then sent.
//
// ScmFollow.form() keeps, per top-level field of a form, the value the gateway was last seen to hold (known), and the
// fields this page sent that the gateway's state has not shown yet (pending), with the time each was sent:
//   changes(now)          the fields of `now` (the form as it stands, an object) whose value differs from the known one:
//                         what to send. A field typed into while a state came is not known with its typed value, so it
//                         is sent when it changes (RACE-13), and a field the page did not change is not sent (RACE-14).
//   sent(fields)          after sending them: each is known with its value and pending from now.
//   follow(held, apply)   at a state, for each field the gateway holds: while a pending field's value is not the one
//                         sent, the field is held back for up to HOLD_MS (apply not called, the sent value kept as
//                         known), so that a state built before the gateway read the change does not put the old value
//                         back (RACE-14); after that the gateway's value wins, as another page or a preset may have set
//                         it since. Every other field becomes known, and apply(key, value) puts it into the form (the
//                         page leaves a field that has the focus as typed). Returns the fields held back.
//   reset()               a new connection: nothing known and nothing pending, so the next change sends the whole form.
// Values compare by their JSON text, an object's keys sorted (canon), so that the gateway's copy compares equal to the
// page's whatever the order of its keys.
"use strict";

(() => {
    const HOLD_MS = 3000;
    const canon = v => {
        if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
        if (v && typeof v === "object")
            return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + canon(v[k])).join(",") + "}";
        return JSON.stringify(v === undefined ? null : v);
    };
    const clock = () => (globalThis.performance && typeof performance.now === "function" ? performance.now() :
        typeof Date === "function" ? Date.now() : 0);

    function form() {
        let known = {};
        const pending = new Map();
        return {
            changes(now) {
                const out = {};
                for (const [k, v] of Object.entries(now || {}))
                    if (v !== undefined && known[k] !== canon(v)) out[k] = v;
                return out;
            },
            sent(fields) {
                const at = ScmFollow.now();
                for (const [k, v] of Object.entries(fields || {})) {
                    const text = canon(v);
                    known[k] = text;
                    pending.set(k, {text, at});
                }
            },
            follow(held, apply) {
                const back = [], t = ScmFollow.now();
                for (const [k, v] of Object.entries(held || {})) {
                    const text = canon(v), p = pending.get(k);
                    if (p) {
                        if (p.text === text) pending.delete(k);
                        else if (t - p.at < HOLD_MS) { back.push(k); continue; }
                        else pending.delete(k);
                    }
                    known[k] = text;
                    if (apply) apply(k, v);
                }
                return back;
            },
            reset() {
                known = {};
                pending.clear();
            },
            isPending: k => pending.has(k),
        };
    }

    globalThis.ScmFollow = {form, canon, HOLD_MS, now: clock};
})();
