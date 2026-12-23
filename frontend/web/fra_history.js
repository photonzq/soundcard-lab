"use strict";
// The FRA page's measurement history (interfaces.md, Section 30.6): every result the page receives, kept in this
// browser's IndexedDB so that it outlives a reload and a restart of the program; which measurements are shown, the
// order they were picked in, the reference and the colours, kept in localStorage. No DOM here: fra.js draws the list.
//
// An entry is {id, no, key, saved_at, result}: id a number of the page's own; no the measurement's number on the page,
// one above the largest number in the list when it arrives, so that a deleted measurement's number can come again (the
// user's choice); key "<engine pid>:<method>:<run>" (a run's
// partial results, a new gate on its impulse and the gateway sending it again all update the same entry), saved_at the
// time it first arrived (ms since 1970), result the gateway's fra_result message as received; fit, where the page's
// curve fit was made of it, its table and the settings that made it (fra_fit.js; framework_plan.md, Section 111.15),
// kept when the gateway sends the result again. Where IndexedDB is missing or refused, the history lives in memory for
// the page's life.
const FraHistory = (() => {
    const DB_NAME = "scm-fra-history", STORE = "entries", STATE_KEY = "scm-ui:/fra:history";
    const COLOURS = 6;          // the colours fra.js cycles through (its HISTORY_COLOURS)
    const DELETED_KEPT = 200;   // the keys of deleted entries remembered, so that a result sent again stays deleted
    const PARTIAL_WRITE_MS = 1000;  // a partial result is written at most once a second; a complete one at once
    let entries = [];           // oldest first
    // norm: per entry id, whether the 1k Norm switch shows it normalized at 1 kHz, kept only where that differs from
    // how it was measured (framework_plan.md, Section 88)
    let state = {shown: [], picks: [], ref: null, colours: {}, deleted: [], next: 1, norm: {}};
    let db = null, loaded = false, failed = "", listener = () => {};
    const pending = [];         // results that arrived before the stored entries were read
    const writeTimers = new Map();

    function readState() {
        try {
            const s = JSON.parse(localStorage.getItem(STATE_KEY) || "null");
            if (s && typeof s === "object") state = {...state, ...s};
        } catch (_) {}
    }
    function saveState() {
        try { localStorage.setItem(STATE_KEY, JSON.stringify(state)); } catch (_) {}
    }

    // the stored state reduced to the entries that exist, the shown ones keeping their colours
    function tidy() {
        const ids = new Set(entries.map(e => e.id));
        state.shown = state.shown.filter(id => ids.has(id));
        state.picks = state.picks.filter(id => state.shown.includes(id));
        if (!ids.has(state.ref)) state.ref = null;
        const norm = {};
        for (const [k, v] of Object.entries(state.norm || {})) if (ids.has(Number(k)) && typeof v === "boolean") norm[k] = v;
        state.norm = norm;
        const colours = {};
        for (const id of state.shown) if (state.colours[id] !== undefined) colours[id] = state.colours[id];
        state.colours = colours;
        for (const id of state.shown) if (colours[id] === undefined) assignColour(id);
        state.next = Math.max(state.next, ...entries.map(e => e.id + 1), 1);
    }

    // the first colour no other shown entry has, so that up to COLOURS shown entries differ; past that, by id
    function assignColour(id) {
        const used = new Set(state.shown.filter(s => s !== id).map(s => state.colours[s]));
        let c = 0;
        while (c < COLOURS && used.has(c)) ++c;
        state.colours[id] = c < COLOURS ? c : id % COLOURS;
    }

    function write(entry) {
        if (!db) return;
        try {
            const tx = db.transaction(STORE, "readwrite");
            tx.objectStore(STORE).put(entry);
            tx.onerror = () => { failed = "the browser refused to keep a measurement: " + (tx.error?.message || "error"); };
        } catch (e) { failed = "the browser refused to keep a measurement: " + e.message; }
    }
    function writeSoon(entry) {
        if (writeTimers.has(entry.id)) return;
        writeTimers.set(entry.id, setTimeout(() => { writeTimers.delete(entry.id); write(entry); }, PARTIAL_WRITE_MS));
    }
    function erase(id) {
        if (!db) return;
        try { db.transaction(STORE, "readwrite").objectStore(STORE).delete(id); } catch (_) {}
    }

    // the number a new entry takes: one above the largest in the list, 1 for an empty list
    const nextNo = () => entries.reduce((m, e) => Math.max(m, e.no || 0), 0) + 1;

    function upsert(result, pid) {
        const key = `${pid ?? "?"}:${result.method}:${result.run}`;
        if (state.deleted.includes(key)) return null;
        let entry = entries.find(e => e.key === key);
        if (entry) {
            entry.result = result;
            if (db) { if (result.partial) writeSoon(entry); else write(entry); }
            return entry;
        }
        entry = {id: state.next++, no: nextNo(), key, saved_at: Date.now(), result};
        entries.push(entry);
        // a new measurement is shown alone and picked last: the others are hidden (the user's choice), a click shows
        // them again; the reference stays marked
        state.shown = [entry.id];
        state.picks = [entry.id];
        state.colours = {};
        assignColour(entry.id);
        saveState();
        write(entry);
        return entry;
    }

    const api = {
        // Reads the stored entries, then calls onChange whenever the history changes; migrate(api) runs once loaded.
        init(onChange, migrate) {
            listener = onChange || listener;
            readState();
            const finish = () => {
                loaded = true;
                // entries stored before they had numbers take them once, in the order they arrived
                for (const e of entries) if (!e.no) { e.no = nextNo(); write(e); }
                tidy();
                if (migrate) migrate(api);
                for (const [result, pid] of pending.splice(0)) upsert(result, pid);
                saveState();
                listener();
            };
            let idb = null;
            try { idb = typeof indexedDB === "undefined" ? null : indexedDB; } catch (_) { idb = null; }
            if (!idb) { finish(); return; }
            let req;
            try { req = idb.open(DB_NAME, 1); } catch (e) { failed = "this browser keeps no history: " + e.message; finish(); return; }
            req.onupgradeneeded = () => req.result.createObjectStore(STORE, {keyPath: "id"});
            req.onerror = () => { failed = "this browser keeps no history: " + (req.error?.message || "refused"); finish(); };
            req.onsuccess = () => {
                db = req.result;
                try {
                    const all = db.transaction(STORE, "readonly").objectStore(STORE).getAll();
                    all.onsuccess = () => {
                        entries = (all.result || []).filter(e => e && e.result && e.key).sort((a, b) => a.id - b.id);
                        finish();
                    };
                    all.onerror = () => { failed = "the stored measurements could not be read"; finish(); };
                } catch (e) { failed = "the stored measurements could not be read: " + e.message; finish(); }
            };
        },
        // A result from the gateway: added, or its entry updated. Returns the entry, or null (deleted, or not yet read).
        add(result, pid) {
            if (!loaded) { pending.push([result, pid]); return null; }
            const entry = upsert(result, pid);
            if (entry) listener();
            return entry;
        },
        // An entry made from something other than a gateway result (the old stored response, a curve fit's synthesized
        // response), shown, and the reference where asRef; picked last unless pick is false, which keeps the
        // measurement picked last as it was.
        addOwn(key, savedAt, result, asRef, pick = true) {
            if (entries.some(e => e.key === key)) return null;
            const entry = {id: state.next++, no: nextNo(), key, saved_at: savedAt, result};
            entries.push(entry);
            state.shown.push(entry.id);
            if (pick) state.picks.push(entry.id);
            else state.picks.unshift(entry.id);
            assignColour(entry.id);
            if (asRef) state.ref = entry.id;
            saveState();
            write(entry);
            listener();
            return entry;
        },
        list() { return entries.slice().reverse(); },  // newest first
        get(id) { return entries.find(e => e.id === id) || null; },
        // the entry of a gateway result (its engine's pid, method and run), or null
        byRun(pid, method, run) { return entries.find(e => e.key === `${pid ?? "?"}:${method}:${run}`) || null; },
        isShown(id) { return state.shown.includes(id); },
        shown() { return entries.filter(e => state.shown.includes(e.id)); },  // oldest first
        colour(id) { return state.colours[id] ?? 0; },
        // the entry picked last that is still shown: the one the buttons act on and the single-result plots show
        last() {
            for (let i = state.picks.length - 1; i >= 0; --i) {
                const e = api.get(state.picks[i]);
                if (e && state.shown.includes(e.id)) return e;
            }
            return null;
        },
        ref() { return api.get(state.ref); },
        // A click: a hidden entry is shown and picked last; a shown one is hidden and leaves the picks.
        toggle(id) {
            if (!api.get(id)) return;
            if (state.shown.includes(id)) {
                state.shown = state.shown.filter(s => s !== id);
                state.picks = state.picks.filter(s => s !== id);
                delete state.colours[id];
            } else {
                state.shown.push(id);
                state.picks = state.picks.filter(s => s !== id).concat(id);
                assignColour(id);
            }
            saveState();
            listener();
        },
        // Shows an entry, where it is hidden, and picks it last (a measurement fitted again while one of its fits of
        // the list was picked; framework_plan.md, Section 146.5).
        pick(id) {
            if (!api.get(id)) return;
            if (!state.shown.includes(id)) {
                state.shown.push(id);
                assignColour(id);
            }
            state.picks = state.picks.filter(s => s !== id).concat(id);
            saveState();
            listener();
        },
        // Deletes an entry for good, and with a measurement its fits of the list: the entries Add to the list made of
        // it, whose result's synthesized.from_id names it (Section 146.5; an entry added before that names its
        // measurement by number only and stays). Every key is remembered, so that the gateway sending a result again
        // adds nothing. Returns the numbers of the fits deleted with it.
        remove(id) {
            const e = api.get(id);
            if (!e) return [];
            const fits = entries.filter(x => x.id !== id && x.result && x.result.synthesized &&
                                             x.result.synthesized.from_id === id);
            const gone = [e, ...fits], ids = new Set(gone.map(x => x.id)), keys = gone.map(x => x.key);
            entries = entries.filter(x => !ids.has(x.id));
            state.deleted = state.deleted.filter(k => !keys.includes(k)).concat(keys).slice(-DELETED_KEPT);
            for (const x of gone)
                if (writeTimers.has(x.id)) { clearTimeout(writeTimers.get(x.id)); writeTimers.delete(x.id); }
            tidy();
            saveState();
            for (const x of gone) erase(x.id);
            listener();
            return fits.map(x => x.no);
        },
        // Whether the 1k Norm switch shows an entry normalized at 1 kHz: as switched, else as measured (`measured`).
        normShown(id, measured) {
            const v = state.norm ? state.norm[id] : undefined;
            return typeof v === "boolean" ? v : !!measured;
        },
        // The 1k Norm switch set for an entry: kept only while it differs from how the entry was measured.
        setNorm(id, on, measured) {
            if (!api.get(id)) return;
            state.norm = state.norm || {};
            if (!!on === !!measured) delete state.norm[id];
            else state.norm[id] = !!on;
            saveState();
            listener();
        },
        // Marks an entry as the reference, or unmarks it when it is the reference already.
        toggleRef(id) {
            if (!api.get(id)) return;
            state.ref = state.ref === id ? null : id;
            saveState();
            listener();
        },
        // The curve fit kept with an entry (its table and the settings that made it), or null to forget it.
        setFit(id, fit) {
            const e = api.get(id);
            if (!e) return;
            if (fit) e.fit = fit;
            else delete e.fit;
            write(e);
            listener();
        },
        problem() { return failed; },
        persistent() { return !!db; },
    };
    return api;
})();
