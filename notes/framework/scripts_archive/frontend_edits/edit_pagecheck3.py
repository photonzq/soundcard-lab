import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''for (const m of html.matchAll(/<select id="([\\w-]+)">([\\s\\S]*?)<\\/select>/g)) {
    const opts = [...m[2].matchAll(/<option value="([^"]*)"( selected)?/g)];
    const sel = opts.find(o => o[2]) || opts[0];
    element(m[1], {value: sel ? sel[1] : "", options: opts.map(o => ({value: o[1]}))});
}
for (const m of html.matchAll(/<input id="([\\w-]+)"[^>]*?(?:value="([^"]*)")?[^>]*>/g)) element(m[1], {value: m[2] || ""});
for (const m of html.matchAll(/<input type="checkbox" id="([\\w-]+)"( checked)?>/g)) element(m[1], {checked: !!m[2]});
for (const m of html.matchAll(/id="([\\w-]+)"/g)) if (!elements[m[1]]) element(m[1]);''',
    '''// A tag's attributes, and its data-* attributes as a dataset (data-trig -> trig).
function attrsOf(text) {
    const a = {};
    for (const m of text.matchAll(/([\\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}
function datasetOf(a) {
    const d = {};
    for (const k of Object.keys(a)) if (k.startsWith("data-")) d[k.slice(5)] = a[k];
    return d;
}
for (const m of html.matchAll(/<select\\b([^>]*)>([\\s\\S]*?)<\\/select>/g)) {
    const a = attrsOf(m[1]);
    const opts = [...m[2].matchAll(/<option value="([^"]*)"( selected)?/g)];
    const sel = opts.find(o => o[2]) || opts[0];
    element(a.id, {value: sel ? sel[1] : "", options: opts.map(o => ({value: o[1]})), dataset: datasetOf(a)});
}
for (const m of html.matchAll(/<input\\b([^>]*)>/g)) {
    const a = attrsOf(m[1]);
    if (!a.id) continue;
    if (a.type === "checkbox") element(a.id, {checked: a.checked !== undefined, dataset: datasetOf(a)});
    else element(a.id, {value: typeof a.value === "string" ? a.value : "", dataset: datasetOf(a)});
}
for (const m of html.matchAll(/id="([\\w-]+)"/g)) if (!elements[m[1]]) element(m[1]);''')
rep('''        querySelectorAll: () => [],
        querySelector: sel => selected[sel] || (selected[sel] = element("query " + sel)),''',
    '''        querySelectorAll: sel => {  // [data-x]: the elements with that data attribute; anything else: none
            const m = /^\\[data-([\\w-]+)\\]$/.exec(sel);
            return m ? Object.values(elements).filter(e => e.dataset && e.dataset[m[1]] !== undefined) : [];
        },
        querySelector: sel => selected[sel] || (selected[sel] = element("query " + sel)),''')
p.write_text(s, encoding="utf-8")
print("harness parses attributes")
