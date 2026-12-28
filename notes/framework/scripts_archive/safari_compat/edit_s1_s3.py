"""The user's choices S1 to S3 of plan Section 171.5, made in the working files: S1 the browsers the pages need, in
frontend/README.md; S2 the copy of a plot's picture started in the click, the PNG given to the clipboard as a promise
(capture.js, interfaces.md Section 9.15), with a check in capture_check.py that clicks Copy picture as a user does and
reads the clipboard back; S3 -webkit-user-select beside each user-select (style.css, impedance.css). Each file must
equal HEAD's (with LF line ends, no NUL byte) before it is edited, each replacement must match once, and a file keeps
its own line ends.

usage: python -I edit_s1_s3.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

EDITS = {
    "frontend/README.md": [
        ("the pages are specified in `notes/framework/interfaces.md`; the design is in `notes/framework/framework_plan.md`\n"
         "(Sections 7, 10 and 14).\n\n## Display settings\n",
         "the pages are specified in `notes/framework/interfaces.md`; the design is in `notes/framework/framework_plan.md`\n"
         "(Sections 7, 10 and 14).\n\n"
         "## Browsers\n\n"
         "The pages need Chrome or Edge 114 or later, Firefox 125 or later (127 for Copy picture), or Safari 17 or later,\n"
         "which every Mac on macOS 12 Monterey or newer can install (`notes/framework/framework_plan.md`, Section 171). The\n"
         "checks run Microsoft Edge on Windows and Google Chrome or Chromium on Linux; Firefox and Safari are not checked.\n\n"
         "## Display settings\n"),
    ],
    "frontend/web/capture.js": [
        ("    async function act(what, pic) {\n"
         "        try {\n"
         "            const blob = await toPng(pic.canvas);\n"
         "            if (what === \"save\") {\n",
         "    async function act(what, pic) {\n"
         "        try {\n"
         "            if (what === \"copy\") {\n"
         "                // The write starts in the click itself, the PNG given as a promise that the clipboard waits for:\n"
         "                // Safari takes a write only during the click's gesture (WebKit, \"Async Clipboard API\",\n"
         "                // webkit.org/blog/10855, Security and Privacy) and would refuse one made after waiting for the PNG.\n"
         "                // A promise as the value is the W3C Clipboard API's ClipboardItemData; Chrome takes it from 98,\n"
         "                // Firefox from 127, Safari from 13.1 (MDN's browser-compat-data; framework_plan.md, Section 171.3).\n"
         "                await navigator.clipboard.write([new ClipboardItem({\"image/png\": toPng(pic.canvas)})]);\n"
         "                say(\"Copied to the clipboard.\");\n"
         "                return;\n"
         "            }\n"
         "            const blob = await toPng(pic.canvas);\n"
         "            if (what === \"save\") {\n"),
        ("            } else if (what === \"copy\") {\n"
         "                await navigator.clipboard.write([new ClipboardItem({\"image/png\": blob})]);\n"
         "                say(\"Copied to the clipboard.\");\n"
         "            } else if (what === \"data\") {\n",
         "            } else if (what === \"data\") {\n"),
    ],
    "frontend/web/style.css": [
        ("body.splitter-dragging { cursor: col-resize; user-select: none; }",
         "body.splitter-dragging { cursor: col-resize; -webkit-user-select: none; user-select: none; }"),
        ("body.splitter-dragging-h { cursor: row-resize; user-select: none; }",
         "body.splitter-dragging-h { cursor: row-resize; -webkit-user-select: none; user-select: none; }"),
        ("    cursor: move;\n    user-select: none;\n",
         "    cursor: move;\n"
         "    -webkit-user-select: none;  /* Safari before 27.3 knows only the prefixed form (framework_plan.md, 171.3) */\n"
         "    user-select: none;\n"),
    ],
    "frontend/web/impedance.css": [
        (".imp-ts-summary { cursor: pointer; user-select: none; list-style-position: outside; }",
         ".imp-ts-summary { cursor: pointer; -webkit-user-select: none; user-select: none; list-style-position: outside; }"),
    ],
    "notes/framework/interfaces.md": [
        ("- *Copy picture*: the PNG put on the clipboard (`navigator.clipboard.write`), offered only in a secure context, that\n"
         "  is a page opened as `localhost` or `127.0.0.1`;\n",
         "- *Copy picture*: the PNG put on the clipboard (`navigator.clipboard.write`), offered only in a secure context, that\n"
         "  is a page opened as `localhost` or `127.0.0.1`. The write starts in the click itself, with the PNG's promise as\n"
         "  the `ClipboardItem`'s value, since Safari takes a write only during the click (framework_plan.md, Section 171.3);\n"),
    ],
    "frontend/checks/capture_check.py": [
        ("- the menu: a right-click opens it with the file's name, Save picture downloads that PNG, Save to the data folder\n"
         "  sends it to the upload (pictures/), Escape closes it, and Shift with the right-click leaves the browser's own menu;\n",
         "- the menu: a right-click opens it with the file's name, Save picture downloads that PNG, Save to the data folder\n"
         "  sends it to the upload (pictures/), Copy picture clicked as a user clicks puts a PNG on the clipboard (the write\n"
         "  started in the click, framework_plan.md, Section 171.3), Escape closes it, and Shift with the right-click leaves\n"
         "  the browser's own menu;\n"),
        ("          m[\"msg\"] == f\"Uploaded pictures/{name} ({len(sent) / 1e6:.1f} MB).\", m)\n"
         "    await cdp.key(\"Escape\")\n",
         "          m[\"msg\"] == f\"Uploaded pictures/{name} ({len(sent) / 1e6:.1f} MB).\", m)\n"
         "    await copy(cdp)\n"
         "    await cdp.key(\"Escape\")\n"),
        ("async def fra_page(cdp, base):\n",
         "COPY_BUTTON = \"\"\"(() => { const r = document.querySelector('.capture-menu [data-do=copy]').getBoundingClientRect();\n"
         "  return {x: r.left + r.width / 2, y: r.top + r.height / 2}; })()\"\"\"\n"
         "CLIPBOARD = \"\"\"(async () => { const items = await navigator.clipboard.read();\n"
         "  const types = items.flatMap(i => [...i.types]);\n"
         "  const b = types.includes('image/png') ? await items[0].getType('image/png') : null;\n"
         "  return {types, size: b ? b.size : 0, head: b ? [...new Uint8Array(await b.slice(0, 8).arrayBuffer())] : []}; })()\"\"\"\n"
         "\n\n"
         "async def copy(cdp):\n"
         "    \"\"\"Copy picture, clicked by the mouse as a user clicks it (a gesture, which a script's click() is not), with the\n"
         "    clipboard allowed and the page focused as a shown window is; then the clipboard read back.\"\"\"\n"
         "    await cdp.call(\"Browser.grantPermissions\", permissions=[\"clipboardReadWrite\", \"clipboardSanitizedWrite\"])\n"
         "    await cdp.call(\"Emulation.setFocusEmulationEnabled\", enabled=True)\n"
         "    b = await cdp.js(COPY_BUTTON)\n"
         "    p = {\"x\": b[\"x\"], \"y\": b[\"y\"], \"button\": \"left\", \"clickCount\": 1}\n"
         "    await cdp.call(\"Input.dispatchMouseEvent\", type=\"mouseMoved\", x=b[\"x\"], y=b[\"y\"])\n"
         "    await cdp.call(\"Input.dispatchMouseEvent\", type=\"mousePressed\", buttons=1, **p)\n"
         "    await cdp.call(\"Input.dispatchMouseEvent\", type=\"mouseReleased\", buttons=0, **p)\n"
         "    m = await menu_state(cdp, lambda m: m and (m[\"msg\"].startswith(\"Copied\") or m[\"msg\"].startswith(\"Not\")),\n"
         "                         timeout=15.0)\n"
         "    clip = await cdp.js(CLIPBOARD) if m and m[\"msg\"] == \"Copied to the clipboard.\" else None\n"
         "    check(\"  Copy picture: a PNG on the clipboard, the write started in the click\",\n"
         "          clip and \"image/png\" in clip[\"types\"] and clip[\"size\"] > 0 and\n"
         "          bytes(clip[\"head\"]) == b\"\\x89PNG\\r\\n\\x1a\\n\", {\"menu\": m, \"clipboard\": clip})\n"
         "\n\n"
         "async def fra_page(cdp, base):\n"),
    ],
}


def main():
    root = Path(sys.argv[1])
    for path, edits in EDITS.items():
        raw = (root / path).read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte (Drive's stale copy); read again later")
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        head = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", f"HEAD:{path}"],
                              capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
        if text != head:
            raise SystemExit(f"{path} differs from HEAD's: another session's edit; nothing written")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f"{path}: {n} matches for {old[:60]!r}; nothing written")
            text = text.replace(old, new)
        EDITS[path] = text  # checked; written below once every file has passed
    for path, text in EDITS.items():
        raw = (root / path).read_bytes()
        out = text.replace("\n", "\r\n") if b"\r\n" in raw else text
        (root / path).write_bytes(out.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
