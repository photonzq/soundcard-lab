"""frontend/checks/meters_page_render_check.py: wait until the gateway's web server answers /meters before the browser
navigates there (the gateway prints its address before it listens, and Edge keeps its error page after one failed
navigation). Run from the repository root."""
import pathlib

P = pathlib.Path(r"frontend\checks\meters_page_render_check.py")
t = P.read_text(encoding="utf-8")
edits = [
    ("from aiohttp import ClientSession  # noqa: E402\n",
     "from aiohttp import ClientError, ClientSession  # noqa: E402\n"),
    ("        await cdp.call(\"Page.navigate\", url=f\"http://127.0.0.1:{args.port}/meters\")\n",
     "        # The gateway prints its address before its web server listens; Edge would keep its error page after a\n"
     "        # navigation that finds nothing, so the page is asked for only once the server answers.\n"
     "        t0 = time.monotonic()\n"
     "        while True:\n"
     "            try:\n"
     "                async with http.get(f\"http://127.0.0.1:{args.port}/meters\") as resp:\n"
     "                    if resp.status == 200:\n"
     "                        break\n"
     "            except (OSError, ClientError):\n"
     "                pass\n"
     "            if time.monotonic() - t0 > 30:\n"
     "                prc.check(\"the gateway serves /meters within 30 s\", False, \"no answer\")\n"
     "                task.cancel()\n"
     "                return\n"
     "            await asyncio.sleep(0.3)\n"
     "        print(f\"  the gateway answered /meters after {time.monotonic() - t0:.1f} s\")\n"
     "        await cdp.call(\"Page.navigate\", url=f\"http://127.0.0.1:{args.port}/meters\")\n"),
]
for old, new in edits:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
P.write_text(t, encoding="utf-8")
print("ok")
