"""Debugging aid for knob_shots.py: opens the main page in the same headless Edge and static server and prints
whether knob.js and the page's knob targets loaded, an attempt to open the knob caught with its exception text, and the
page's errors. It found the disk cache's failed reads (ERR_CACHE_READ_FAILURE) behind the first run's failures.

Usage: python knob_shots_debug.py <repository root> <out dir>"""
import asyncio, sys
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks
async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        print(await cdp.js("location.href + ' | ' + typeof Knob + ' ' + typeof KNOB_TONE + ' ' + (document.getElementById('fold-tone') ? 'fold ok' : 'no fold')"))
        print(await cdp.js("try { KNOB_TONE.max = () => 23999.999; Knob.open(KNOB_TONE, document.getElementById('freq-knob')); 'ok' } catch (e) { String(e) + ' ' + e.stack }"))
        print("errors:", cdp.errors)
        task.cancel(); await ws.close()
ks.run = run
ks.main()
