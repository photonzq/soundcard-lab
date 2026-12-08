"""frontend/checks/meters_page_render_check.py: before pressing Default panels, check that the browser shows the Meters
page (not Edge's error page, where reading localStorage throws), and report the exception text of the click itself or
of its handler. Run from the repository root."""
import pathlib

P = pathlib.Path(r"frontend\checks\meters_page_render_check.py")
t = P.read_text(encoding="utf-8")
old = (
    "        await asyncio.sleep(4.0)\n"
    "        await cdp.js(\"localStorage.removeItem('scm.meters.v1'); document.getElementById('mt-default').click()\")\n"
    "        await asyncio.sleep(1.0)\n")
new = (
    "        await asyncio.sleep(4.0)\n"
    "        # The page must be the Meters page: on Edge's error page (a gateway that did not start, or another one on the\n"
    "        # port) reading localStorage throws, and no element of this page exists.\n"
    "        where = await cdp.js(\"location.href + ' | ' + document.title + ' | default button: ' + \"\n"
    "                             \"!!document.getElementById('mt-default')\")\n"
    "        here = where.startswith(f\"http://127.0.0.1:{args.port}/meters |\") and where.endswith(\"true\")\n"
    "        prc.check(\"the browser shows the Meters page\", here, where)\n"
    "        if not here:\n"
    "            prc.check(\"no JavaScript errors\", not cdp.errors, \"; \".join(cdp.errors[:3]))\n"
    "            task.cancel()\n"
    "            return\n"
    "        n_err = len(cdp.errors)\n"
    "        err = await cdp.js(\"(() => { try { localStorage.removeItem('scm.meters.v1'); \"\n"
    "                           \"document.getElementById('mt-default').click(); return ''; } \"\n"
    "                           \"catch (e) { return String((e && e.stack) || e); } })()\")\n"
    "        await asyncio.sleep(1.0)\n"
    "        # an exception in the button's handler does not reach the caller; the browser reports it as an error event\n"
    "        prc.check(\"Default panels runs without an error\", err == \"\" and len(cdp.errors) == n_err,\n"
    "                  err or \"; \".join(cdp.errors[n_err:n_err + 3]))\n")
assert t.count(old) == 1
P.write_text(t.replace(old, new), encoding="utf-8")
print("ok")
