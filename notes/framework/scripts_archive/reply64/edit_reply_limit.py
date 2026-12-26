"""The command reply widened from 32 to 64 bytes (command_ring.h, interfaces.md Section 4): the engine's comments, its
two compile-time checks and the diagnostics' checks that state a reply's room as 31 characters (32 bytes) are set to 63
characters (64 bytes). Each replacement must match exactly once in its file; the files keep their line ends.

  python edit_reply_limit.py      (from the repository's root)
"""
from pathlib import Path

EDITS = {
    "engine/apps/engine_main.cpp": [
        ("a reply holds at most 31 characters\n// (CommandRecord.reply;", "a reply holds at most 63 characters\n// (CommandRecord.reply;"),
        ('"an FRA reply holds at most 31 characters"', '"an FRA reply holds at most 63 characters"'),
        ("The reply names the cause in 31 characters;", "The reply names the cause in 63 characters;"),
    ],
    "engine/src/fra_run.cpp": [
        ("which holds at most 31 characters (CommandRecord.reply, 32 bytes;",
         "which holds at most 63 characters (CommandRecord.reply, 64 bytes;"),
        ('static_assert(N <= 32, "an FRA reply holds at most 31 characters");',
         'static_assert(N <= 64, "an FRA reply holds at most 63 characters");'),
    ],
    "engine/diagnostics/dsp_checks.cpp": [
        ('check("target 1: the reply fits CommandRecord::reply[32] (1 = fits)",\n'
         '          said != nullptr && std::strlen(said) < 32, 1, 0);',
         'check("target 1: the reply fits CommandRecord::reply[64] (1 = fits)",\n'
         '          said != nullptr && std::strlen(said) < 64, 1, 0);'),
        ('check("target -1: the reply fits CommandRecord::reply[32] (1 = fits)",\n'
         '          said != nullptr && std::strlen(said) < 32, 1, 0);',
         'check("target -1: the reply fits CommandRecord::reply[64] (1 = fits)",\n'
         '          said != nullptr && std::strlen(said) < 64, 1, 0);'),
        ("it fits the reply's 31 characters (CommandRecord.reply,", "it fits the reply's 63 characters (CommandRecord.reply,"),
        ('fits a reply (1 = at most 31 characters)").c_str(),\n'
         '          text != nullptr && std::strlen(text) <= 31 ? 1.0 : 0.0, 1.0, 0.0);',
         'fits a reply (1 = at most 63 characters)").c_str(),\n'
         '          text != nullptr && std::strlen(text) <= 63 ? 1.0 : 0.0, 1.0, 0.0);'),
        ('check("the replies fit CommandRecord::reply[32] (longest, characters)", static_cast<double>(longest) < 32, 1, 0);',
         'check("the replies fit CommandRecord::reply[64] (longest, characters)", static_cast<double>(longest) < 64, 1, 0);'),
    ],
    "engine/src/gen_commands.cpp": [
        ("in at most 31 characters (the reply field of a command record)",
         "in at most 63 characters (the reply field of a command record)"),
    ],
    "engine/src/gen_filter.h": [("most 31 characters): a streaming kind", "most 63 characters): a streaming kind")],
    "engine/src/gen_mod.h": [("the setting is refused (at most 31 characters).", "the setting is refused (at most 63 characters).")],
    "engine/src/harmonics_command.h": [("to the reason, at most 31 characters (the reply field).",
                                         "to the reason, at most 63 characters (the reply field).")],
    "engine/src/input_controls_platform.h": [("`reply` (at most 31 characters)", "`reply` (at most 63 characters)")],
    "engine/src/lockin.cpp": [
        ('"time constant at most 10000 s";  // a reply holds 31 characters',
         '"time constant at most 10000 s";  // a reply holds 63 characters'),
        ('"mean longer than 2^26 frames";  // a synchronous mean; a reply holds 31 characters',
         '"mean longer than 2^26 frames";  // a synchronous mean; a reply holds 63 characters'),
        ("// fits CommandRecord::reply[32] (interfaces.md, Section 8.3)",
         "// fits CommandRecord::reply[64] (interfaces.md, Section 8.3)"),
    ],
    "engine/src/meters.h": [("else the reason (at most 31 characters) with", "else the reason (at most 63 characters) with")],
    "engine/src/zoom.cpp": [("each reason fits a command's reply (31 characters; command_ring.h)",
                             "each reason fits a command's reply (63 characters; command_ring.h)")],
}
# gen_commands.cpp's two "// 31 characters, a reply's room" say that literal's own length, which a 64-byte reply also
# holds: they become "31 characters, within a reply's 63"
TWICE = ("gen_commands.cpp", '"period: power of 2, 16 to 2^24");  // 31 characters, a reply\'s room',
         '"period: power of 2, 16 to 2^24");  // 31 characters, within a reply\'s 63')


def main():
    for path, pairs in EDITS.items():
        p = Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        t = raw.decode("utf-8").replace("\r\n", "\n")
        if path.endswith(TWICE[0]):
            n = t.count(TWICE[1])
            if n != 2:
                raise SystemExit(f"{path}: {n} copies of the period refusal, not 2")
            t = t.replace(TWICE[1], TWICE[2])
        for old, new in pairs:
            n = t.count(old)
            if n != 1:
                raise SystemExit(f"{path}: {n} copies of {old[:60]!r}")
            t = t.replace(old, new)
        p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
