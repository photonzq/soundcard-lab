"""The scripts that start a headless Edge end it in full and never reach an old one (page_render_check's free_port and
stop_edge, as the render checks do since edge_cleanup.py): ending the launcher process left the browser running on
its debugging port, and a later run reached that old browser's tab. Applied to frontend/checks/retune_live_check.py,
scripts_archive/knob/knob_shots.py and scripts_archive/frontend_edits/fft_dialog_shots.py.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("frontend/checks/retune_live_check.py", [
    ("""async def part_pages(http, page, args, out):
    f, d = args.freq, args.delta
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))""",
     """async def part_pages(http, page, args, out):
    global CDP
    f, d = args.freq, args.delta
    CDP = prc.free_port(CDP)  # never a browser left from an earlier run
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))"""),
    ("""        except subprocess.TimeoutExpired:
            edge.kill()
        shutil.rmtree(profile, ignore_errors=True)""",
     """        except subprocess.TimeoutExpired:
            edge.kill()
        prc.stop_edge(profile)  # the launcher hands over to a browser process of its own
        shutil.rmtree(profile, ignore_errors=True)"""),
])
for rel in ("notes/framework/scripts_archive/knob/knob_shots.py",
            "notes/framework/scripts_archive/frontend_edits/fft_dialog_shots.py"):
    patch(rel, [
        ("""def main():
    OUT.mkdir(parents=True, exist_ok=True)""",
         """def main():
    global CDP
    CDP = prc.free_port(CDP)  # never a browser left from an earlier run
    OUT.mkdir(parents=True, exist_ok=True)"""),
        ("""        except subprocess.TimeoutExpired:
            edge.kill()""",
         """        except subprocess.TimeoutExpired:
            edge.kill()
        prc.stop_edge(profile)  # the launcher hands over to a browser process of its own"""),
    ])
