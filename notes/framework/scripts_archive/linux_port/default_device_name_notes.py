"""The Linux shared stream's name made the device list's ("Default input (PipeWire)", engine/src/alsa_stream.cpp), in the
notes: interfaces.md Section 27.3 says the open stream carries the list's name and why; preset_file_format.md gives the
Linux names as the list has them. EDITS is also what commit_check_fixes_07cef767.py applies to HEAD's copies, other sessions'
uncommitted edits staying out. Anchored edits; each anchor must occur once. Run from the repository's root."""
from pathlib import Path

EDITS = {
    "notes/framework/interfaces.md": [
        ("program holds the card) and `mix_rate` and `mix_channels` zero. Shared mode takes `default` only; a card's identifier\nwith shared mode is refused, and so is `default` with exclusive mode. With no identifier, exclusive mode opens the\nfirst card's PCM of the direction. A card that PipeWire holds cannot be opened exclusively: the open fails with a\nmessage saying so (Section 37.1 of the plan).\n",
         'program holds the card) and `mix_rate` and `mix_channels` zero. A stream open on a device carries the name the list\ngives it (the state\'s `input.device` and `output.device`), the shared one too ("Default input (PipeWire)" where the list\nnames it so), so that a name kept from the state, as a preset keeps it, finds the device in the list again; up to\n07cef767 the shared stream was named "Default input" without the description, and a preset saved in shared mode skipped\nits own device as not present (framework_plan.md, Section 37.5). Shared mode takes `default` only; a card\'s identifier\nwith shared mode is refused, and so is `default` with exclusive mode. With no identifier, exclusive mode opens the first\ncard\'s PCM of the direction. A card that PipeWire holds cannot be opened exclusively: the open fails with a message\nsaying so (Section 37.1 of the plan).\n'),
    ],
    "notes/framework/preset_file_format.md": [
        ("| `\"default\"` for the device \"Default input\" (PipeWire's, shared); `\"exclusive\"` for a card |",
         "| `\"default\"` for the device \"Default input (PipeWire)\" (PipeWire's, shared); `\"exclusive\"` for a card |"),
        ("| `\"shared\"` for \"Default output\"; `\"exclusive\"` for a card |",
         "| `\"shared\"` for \"Default output (PipeWire)\"; `\"exclusive\"` for a card |"),
        ("  the first device listed, which on Linux is \"Default input\" or \"Default output\".",
         "  the first device listed, which on Linux is \"Default input (PipeWire)\" or \"Default output (PipeWire)\"."),
        ("shared mode is PipeWire's \"Default input\" (Table 6).",
         "shared mode is PipeWire's \"Default input (PipeWire)\" (Table 6)."),
    ],
}


def apply(text, edits, name):
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{name}: anchor found {n} times: {old[:70]!r}")
        text = text.replace(old, new)
    return text


def main():
    for path, edits in EDITS.items():
        p = Path(path)
        p.write_text(apply(p.read_text(encoding="utf-8"), edits, path), encoding="utf-8", newline="\n")
        print("patched", path)


if __name__ == "__main__":
    main()
