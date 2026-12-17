"""Run one of the figure scripts with its figure folder replaced by another folder, so that a re-rendered figure can be
compared with the one the note embeds before it is overwritten. The script is loaded from its path, its module-level
FIG is set to OUTDIR, and its main() runs with the remaining arguments as its own command line.

    python render_figure_to.py OUTDIR SCRIPT.py [the script's own arguments ...]"""
import importlib.util
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out, script = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    spec = importlib.util.spec_from_file_location(script.stem, script)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(script.parent))  # the figure scripts import their neighbours
    spec.loader.exec_module(mod)
    if not hasattr(mod, "FIG"):
        sys.exit(f"{script.name} has no module-level FIG to redirect")
    mod.FIG = out
    out.mkdir(parents=True, exist_ok=True)
    sys.argv = [str(script)] + sys.argv[3:]
    mod.main()


if __name__ == "__main__":
    main()
