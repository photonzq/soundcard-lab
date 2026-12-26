"""The second part of the command reply's widening (edit_reply_limit.py did the engine and dsp_checks' bounds): the
remaining checks that hold particular refusals to a reply's room, and their comments, now say 63 characters and test
<= 63; the texts themselves are unchanged and fit either way. Each replacement must match exactly once.

  python edit_reply_limit_checks.py      (from the repository's root)
"""
from pathlib import Path

EDITS = {
    "engine/diagnostics/command_checks.cpp": [
        ("// Each refusal names its reason (at most 31 characters, the reply field).",
         "// Each refusal names its reason (at most 63 characters, the reply field)."),
        ("with a reason that fits the\n// 31 characters of a command's reply;", "with a reason that fits the\n// 63 characters of a command's reply;"),
        ('"refused, naming 2^24 in 31 characters (1 = yes)"', '"refused, naming 2^24 in 63 characters (1 = yes)"'),
        ('std::strstr(why, "2^24") != nullptr && std::strlen(why) <= 31, 1, 0);',
         'std::strstr(why, "2^24") != nullptr && std::strlen(why) <= 63, 1, 0);'),
    ],
    "engine/diagnostics/dsp_checks.cpp": [
        ('"FRA replies: each fits the 31 characters of a reply and names its cause\\n"',
         '"FRA replies: each fits the 63 characters of a reply and names its cause\\n"'),
        ("// reason fits the 31 characters of a command's reply (interfaces.md, Section 8.3).",
         "// reason fits the 63 characters of a command's reply (interfaces.md, Section 8.3)."),
        ('check("tau of 1e308 s refused, naming 10000 s within 31 characters (1 = yes)",\n'
         '          why != nullptr && std::strstr(why, "10000 s") && std::strlen(why) <= 31, 1, 0);',
         'check("tau of 1e308 s refused, naming 10000 s within 63 characters (1 = yes)",\n'
         '          why != nullptr && std::strstr(why, "10000 s") && std::strlen(why) <= 63, 1, 0);'),
        ('check("synchronous mean at 1e-20 Hz refused, naming 2^26 within 31 characters (1 = yes)",\n'
         '          why != nullptr && std::strstr(why, "2^26") && std::strlen(why) <= 31, 1, 0);',
         'check("synchronous mean at 1e-20 Hz refused, naming 2^26 within 63 characters (1 = yes)",\n'
         '          why != nullptr && std::strstr(why, "2^26") && std::strlen(why) <= 63, 1, 0);'),
    ],
    "frontend/checks/device_loss_live_check.py": [
        ("(the engine's reply holds 31 characters)", "(the engine's reply holds 63 characters)"),
    ],
}


def main():
    for path, pairs in EDITS.items():
        p = Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        t = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in pairs:
            n = t.count(old)
            if n != 1:
                raise SystemExit(f"{path}: {n} copies of {old[:60]!r}")
            t = t.replace(old, new)
        p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
