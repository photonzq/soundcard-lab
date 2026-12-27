"""The pages without ASIO (framework_plan.md, Section 110.22): the Settings dialog asks for Steinberg's logo file only
when the logo shows, and the generator page's Margin bubble shows its two sentences on ASIO only while the device lists
hold an ASIO driver or the output runs on one; the two page checks check both.

Each edit is an exact replacement whose old text must occur once; a file that already holds the new text is left as it
is, so that the script can run again. Line ends are kept as the file has them (CRLF or LF).

    python edit_pages_without_asio.py <root>

<root> is the repository's root, or a folder holding the same relative paths (the commit script runs it on HEAD's text).
"""
import os
import sys

ROOT = sys.argv[1]

EDITS = {
    "frontend/web/settings.js": [
        ("            // the ASIO Compatible logo beside the lists while they hold a driver, as Steinberg's Usage Guidelines ask\n"
         "            // of a dialog that enables ASIO (Section 1 f); the artwork unaltered, its trademark line its own\n"
         "            '<span id=\"asio-mark\" class=\"asio-mark\" hidden><img id=\"asio-logo\" src=\"/static/asio-compatible-logo.png\" ' +\n"
         "            'width=\"80\" alt=\"ASIO Compatible. ASIO is a registered trademark of Steinberg Media Technologies GmbH.\">' +\n",
         "            // the ASIO Compatible logo beside the lists while they hold a driver, as Steinberg's Usage Guidelines ask\n"
         "            // of a dialog that enables ASIO (Section 1 f); the artwork unaltered, its trademark line its own. Its file\n"
         "            // is named in data-src and asked for only when the logo first shows (update): a browser fetches an\n"
         "            // image's src even inside a hidden element, and a build whose engine offers no ASIO driver leaves the\n"
         "            // file out (framework_plan.md, Section 110.22)\n"
         "            '<span id=\"asio-mark\" class=\"asio-mark\" hidden>' +\n"
         "            '<img id=\"asio-logo\" data-src=\"/static/asio-compatible-logo.png\" width=\"80\" ' +\n"
         "            'alt=\"ASIO Compatible. ASIO is a registered trademark of Steinberg Media Technologies GmbH.\">' +\n"),
        ("        put($(\"asio-mark\"), \"hidden\", !anyAsio(dv));\n",
         "        // the logo's file asked for when the logo first shows, so never in a build without ASIO (Section 110.22)\n"
         "        const asioListed = anyAsio(dv), logo = $(\"asio-logo\");\n"
         "        if (asioListed && !logo.src) logo.src = logo.dataset.src;\n"
         "        put($(\"asio-mark\"), \"hidden\", !asioListed);\n"),
    ],
    "frontend/web/generator.html": [
        ("(10 ms unless set when the engine starts). On an ASIO driver the margin is left out of the offset, ",
         "(10 ms unless set when the engine starts).<span id=\"d-pmargin-asio\" hidden> On an ASIO driver the margin is "
         "left out of the offset, "),
        ("and the margin sets only the ramps.</span></label>",
         "and the margin sets only the ramps.</span></span></label>"),
    ],
    "frontend/web/generator.js": [
        ("function showState(m) {\n",
         "// The Margin bubble's two sentences on ASIO, shown only while the device lists hold an ASIO driver or the output\n"
         "// runs on one, the rule by which the Settings dialog shows the ASIO Compatible logo (settings.js): Linux, Android\n"
         "// and a computer without a driver have none (framework_plan.md, Section 110.22).\n"
         "function showAsioTexts(m) {\n"
         "    const listed = [\"inputs\", \"outputs\"].some(k => ((m.devices || {})[k] || []).some(d => d && d.backend === \"asio\"));\n"
         "    put($(\"d-pmargin-asio\"), \"hidden\", !(listed || !!(m.output && m.output.asio)));\n"
         "}\n"
         "\n"
         "function showState(m) {\n"),
        ("    showOutputStream(m);\n",
         "    showOutputStream(m);\n"
         "    showAsioTexts(m);\n"),
    ],
    "frontend/checks/page_logic_check.js": [
        ("    for (const m of text.matchAll(/<\\w+\\b([^>]*\\bid=\"[\\w-]+\"[^>]*)>/g)) {  // other tags with an id, with their dataset\n"
         "        const a = attrsOf(m[1]);\n"
         "        if (!elements[a.id]) element(a.id, {dataset: datasetOf(a)});\n",
         "    for (const m of text.matchAll(/<\\w+\\b([^>]*\\bid=\"[\\w-]+\"[^>]*)>/g)) {  // other tags with an id, with their dataset\n"
         "        const a = attrsOf(m[1]);  // and an image's src, which a browser fetches as soon as the markup names it\n"
         "        if (!elements[a.id]) element(a.id, typeof a.src === \"string\" ? {dataset: datasetOf(a), src: a.src}\n"
         "                                                                      : {dataset: datasetOf(a)});\n"),
        ("asioList.devices.outputs.push(asioDev(\"output\"));\n"
         "deliver(JSON.stringify(asioList));\n",
         "asioList.devices.outputs.push(asioDev(\"output\"));\n"
         "check(\"no driver listed so far: the logo's file not asked for (1 = no address; Section 110.22)\",\n"
         "      elements[\"asio-logo\"].src ? 0 : 1, 1, 0);\n"
         "deliver(JSON.stringify(asioList));\n"),
        ("check(\"  the ASIO Compatible logo shown beside the lists (1 = shown)\", elements[\"asio-mark\"].hidden ? 0 : 1, 1, 0);\n",
         "check(\"  the ASIO Compatible logo shown beside the lists (1 = shown)\", elements[\"asio-mark\"].hidden ? 0 : 1, 1, 0);\n"
         "check(\"  its file asked for now (1 = /static/asio-compatible-logo.png)\",\n"
         "      elements[\"asio-logo\"].src === \"/static/asio-compatible-logo.png\" ? 1 : 0, 1, 0);\n"),
    ],
    "frontend/checks/generator_page_check.js": [
        ("console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n",
         "// ---- the Margin bubble's two sentences on ASIO (framework_plan.md, Section 110.22) ----------------------------------\n"
         "// shown only while the device lists hold an ASIO driver or the output runs on one; the states above list no device\n"
         "{\n"
         "    console.log(\"the Margin bubble's sentences on ASIO\");\n"
         "    const bubble = (html.match(/<span id=\"d-pmargin-help\"[\\s\\S]*?<\\/label>/) || [\"\"])[0];\n"
         "    check(\"the bubble holds them in a span of their own, hidden in the markup (1 = yes)\",\n"
         "          /<span id=\"d-pmargin-asio\" hidden> On an ASIO driver the margin is left out/.test(bubble) ? 1 : 0, 1, 0);\n"
         "    check(\"  and the page has no other ASIO text (1 = none)\",\n"
         "          /ASIO/.test(html.replace(/<span id=\"d-pmargin-asio\" hidden>[\\s\\S]*?<\\/span>/, \"\")) ? 0 : 1, 1, 0);\n"
         "    // null where the markup lacks the span, so that each check below fails rather than the script\n"
         "    const sentences = elements[\"d-pmargin-asio\"] || {hidden: null};\n"
         "    const base = JSON.parse(stateMsg(stream(\"output\", 2), srcs));\n"
         "    const dev = (dir, backend) => ({direction: dir, id: backend === \"asio\" ? \"asio:Test\" : `{${dir}}`,\n"
         "                                    name: \"Test\", default: false, backend});\n"
         "    const withDevices = (ins, outs, over) =>\n"
         "        JSON.stringify(Object.assign({}, base, {devices: {inputs: ins, outputs: outs}}, over));\n"
         "    check(\"  no device list in the state: hidden (1 = yes)\", sentences.hidden === true ? 1 : 0, 1, 0);\n"
         "    deliver(withDevices([dev(\"input\", \"system\")], [dev(\"output\", \"system\")]));\n"
         "    check(\"  system devices only, as on Linux and Android: hidden (1 = yes)\", sentences.hidden === true ? 1 : 0,\n"
         "          1, 0);\n"
         "    deliver(withDevices([dev(\"input\", \"system\"), dev(\"input\", \"asio\")], [dev(\"output\", \"asio\")]));\n"
         "    check(\"  an ASIO driver in the lists: shown (1 = yes)\", sentences.hidden === false ? 1 : 0, 1, 0);\n"
         "    deliver(withDevices([], [], {output: Object.assign(stream(\"output\", 2), {asio: true})}));\n"
         "    check(\"  the output on a driver while the lists are empty: shown (1 = yes)\",\n"
         "          sentences.hidden === false ? 1 : 0, 1, 0);\n"
         "    deliver(withDevices([dev(\"input\", \"system\")], [dev(\"output\", \"system\")]));\n"
         "    check(\"  the driver gone: hidden again (1 = yes)\", sentences.hidden === true ? 1 : 0, 1, 0);\n"
         "}\n"
         "\n"
         "console.log(failed.length ? `${failed.length} checks failed: ${failed.join(\"; \")}` : \"all checks passed\");\n"),
    ],
}


def edit(rel, pairs):
    path = os.path.join(ROOT, rel)
    with open(path, "rb") as fh:
        raw = fh.read()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    changed = 0
    for old, new in pairs:
        if text.count(new) == 1 and text.count(old) == (1 if old in new else 0):
            continue  # done by an earlier run (an insert's new text holds its old text)
        n = text.count(old)
        if n != 1:
            sys.exit(f"{rel}: the text to replace occurs {n} times, not once: {old[:70]!r}")
        text = text.replace(old, new)
        changed += 1
    out = text.replace("\n", "\r\n") if crlf else text
    if changed:
        tmp = path + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(out.encode("utf-8"))
        os.replace(tmp, path)
    print(f"{rel}: {changed} of {len(pairs)} edits made ({'CRLF' if crlf else 'LF'})")


for rel, pairs in EDITS.items():
    edit(rel, pairs)
