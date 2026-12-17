"""First change to ../lockin_temperature.py after its first run (it was run from standard input then; kept here as the
record): the fitted model drawn only where the lock-in has means, the printed text kept ASCII (urad for microradian,
which a Windows console showed as a stray character), and the X-Y figure's x labels shortened so that they no longer
ran into each other. Each replacement must match once, so the script stops on the changed file.

    python patch_mask_labels.py   (from this folder)
"""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "lockin_temperature.py"
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)


rep("""    curve = f["a"] + f["b"] * th + f["c"] * tdev
""", """    curve = f["a"] + f["b"] * th + f["c"] * tdev
    curve[~ok] = np.nan  # drawn only where the lock-in has means
""")
rep("""def say(text=""):
    print(text)
    OUT.append(text)""", """def say(text=""):
    text = text.replace("\\u00b5", "u")  # urad: the printed text stays ASCII for any console
    print(text)
    OUT.append(text)""")
rep("""        ax.set_xlabel(f"Temperature, {avg_min:g}-min average (°C)")""",
    """        ax.set_xlabel(f"{avg_min:g}-min mean $T$ (°C)")""")
rep("""        ax2.set_xlabel(r"Lagged temperature, $T_\\tau$ (°C)")""", """        ax2.set_xlabel(r"Lagged $T_\\tau$ (°C)")""")
p.write_text(s, encoding="utf-8")
print("ok")
