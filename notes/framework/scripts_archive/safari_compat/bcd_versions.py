"""Plan Section 171, Table 396: the Safari (macOS), Safari on iOS, Chrome and Firefox versions that added each web
feature the pages use, from MDN's browser-compat-data (https://github.com/mdn/browser-compat-data, CC0), fetched raw
from its main branch into OUTDIR (a file already there is read again rather than fetched). Also fetches
browsers/safari.json, whose release dates fig_safari_features.py reads. The features were found by searching
frontend/web for each name (Section 171.1).

usage: python -I bcd_versions.py OUTDIR
"""
import json
import os
import sys
import urllib.request

BASE = "https://raw.githubusercontent.com/mdn/browser-compat-data/main/"

# (label, file, key path inside the file)
FEATURES = [
    ("popover attribute", "html/global_attributes.json", "html.global_attributes.popover"),
    ("HTMLElement.showPopover", "api/HTMLElement.json", "api.HTMLElement.showPopover"),
    (":popover-open", "css/selectors/popover-open.json", "css.selectors.popover-open"),
    ("Element.checkVisibility", "api/Element.json", "api.Element.checkVisibility"),
    ("checkVisibility visibilityProperty", "api/Element.json",
     "api.Element.checkVisibility.options_visibilityProperty_parameter"),
    ("DecompressionStream", "api/DecompressionStream.json", "api.DecompressionStream"),
    ("DecompressionStream deflate", "api/DecompressionStream.json",
     "api.DecompressionStream.DecompressionStream.deflate"),
    ("Clipboard.write", "api/Clipboard.json", "api.Clipboard.write"),
    ("ClipboardItem", "api/ClipboardItem.json", "api.ClipboardItem"),
    ("ClipboardItem constructor", "api/ClipboardItem.json", "api.ClipboardItem.ClipboardItem"),
    ("Array.prototype.at", "javascript/builtins/Array.json", "javascript.builtins.Array.at"),
    ("Object.hasOwn", "javascript/builtins/Object.json", "javascript.builtins.Object.hasOwn"),
    ("BroadcastChannel", "api/BroadcastChannel.json", "api.BroadcastChannel"),
    ("HTMLDialogElement.show", "api/HTMLDialogElement.json", "api.HTMLDialogElement.show"),
    ("WebGL2RenderingContext", "api/WebGL2RenderingContext.json", "api.WebGL2RenderingContext"),
    ("ResizeObserver", "api/ResizeObserver.json", "api.ResizeObserver"),
    ("Element.setPointerCapture", "api/Element.json", "api.Element.setPointerCapture"),
    ("Blob.stream", "api/Blob.json", "api.Blob.stream"),
    ("logical OR assignment ||=", "javascript/operators/logical_or_assignment.json",
     "javascript.operators.logical_or_assignment"),
    ("nullish assignment ??=", "javascript/operators/nullish_coalescing_assignment.json",
     "javascript.operators.nullish_coalescing_assignment"),
    (":has()", "css/selectors/has.json", "css.selectors.has"),
    (":is()", "css/selectors/is.json", "css.selectors.is"),
    (":focus-visible", "css/selectors/focus-visible.json", "css.selectors.focus-visible"),
    ("@container", "css/at-rules/container.json", "css.at-rules.container"),
    ("container-type", "css/properties/container-type.json", "css.properties.container-type"),
    ("color-mix()", "css/types/color.json", "css.types.color.color-mix"),
    ("accent-color", "css/properties/accent-color.json", "css.properties.accent-color"),
    ("overscroll-behavior", "css/properties/overscroll-behavior.json", "css.properties.overscroll-behavior"),
    ("scrollbar-gutter", "css/properties/scrollbar-gutter.json", "css.properties.scrollbar-gutter"),
    ("user-select", "css/properties/user-select.json", "css.properties.user-select"),
    ("touch-action", "css/properties/touch-action.json", "css.properties.touch-action"),
    ("contain", "css/properties/contain.json", "css.properties.contain"),
    ("inset", "css/properties/inset.json", "css.properties.inset"),
    ("gap in flex layout", "css/properties/gap.json", "css.properties.gap.flex_context"),
    ("line-clamp", "css/properties/line-clamp.json", "css.properties.line-clamp"),
    ("@font-face ascent-override", "css/at-rules/font-face.json", "css.at-rules.font-face.ascent-override"),
    ("@font-face descent-override", "css/at-rules/font-face.json", "css.at-rules.font-face.descent-override"),
    ("@font-face line-gap-override", "css/at-rules/font-face.json", "css.at-rules.font-face.line-gap-override"),
    ("@font-face size-adjust", "css/at-rules/font-face.json", "css.at-rules.font-face.size-adjust"),
    ("@font-face unicode-range", "css/at-rules/font-face.json", "css.at-rules.font-face.unicode-range"),
    ("font-display", "css/at-rules/font-face.json", "css.at-rules.font-face.font-display"),
    ("MathML math", "mathml/elements/math.json", "mathml.elements.math"),
    ("summary display list-item", "html/elements/summary.json", "html.elements.summary.display_list_item"),
]


def fetch(path, outdir):
    local = os.path.join(outdir, path.replace("/", "__"))
    if not os.path.exists(local):
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            data = r.read()
        with open(local, "wb") as f:
            f.write(data)
    with open(local, "rb") as f:
        return json.loads(f.read())


def describe(stmt):
    if stmt is None:
        return "?"
    stmts = stmt if isinstance(stmt, list) else [stmt]
    out = []
    for s in stmts:
        v = s.get("version_added")
        txt = str(v)
        if s.get("version_removed"):
            txt += " (removed " + str(s["version_removed"]) + ")"
        if s.get("prefix"):
            txt += " prefix " + s["prefix"]
        if s.get("alternative_name"):
            txt += " as " + s["alternative_name"]
        if s.get("partial_implementation"):
            txt += " partial"
        if s.get("flags"):
            txt += " flag"
        out.append(txt)
    return " | ".join(out)


def main():
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    fetch("browsers/safari.json", outdir)
    cache = {}
    for label, path, key in FEATURES:
        try:
            if path not in cache:
                cache[path] = fetch(path, outdir)
            node = cache[path]
            for part in key.split("."):
                node = node[part]
            sup = node["__compat"]["support"]
            if sup.get("safari_ios") == "mirror":
                sup = dict(sup, safari_ios=sup.get("safari"))
            print(f"{label:38s} | safari {describe(sup.get('safari'))} | ios {describe(sup.get('safari_ios'))}"
                  f" | chrome {describe(sup.get('chrome'))} | firefox {describe(sup.get('firefox'))}")
        except Exception as e:  # a key that moved in the data
            print(f"{label:38s} not found ({type(e).__name__}: {e})")


main()
