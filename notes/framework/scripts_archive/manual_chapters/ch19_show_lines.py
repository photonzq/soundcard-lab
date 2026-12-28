"""A quick look at three stretches of notes/manual/ch19_spectrum.md with each line's length, to see the lines that
ch19_fixes_round1.py listed (two prose lines over 120 characters, one line ending in a hyphen); kept as the record.
The line numbers are those of the chapter at the time. Usage: python ch19_show_lines.py, in notes/manual.
"""
L = open("ch19_spectrum.md", encoding="utf-8").read().split("\n")
for a, b in [(168, 178), (396, 405), (470, 480)]:
    print(f"--- lines {a}-{b}")
    for i in range(a - 1, b):
        print(f"{i + 1:4d} [{len(L[i]):3d}] {L[i]}")
