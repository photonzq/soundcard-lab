import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''microphone. Starts its own engine with both streams in shared mode, talks to it directly (no gateway), and stops it with
the SHUTDOWN command. Plays sound for about 20 seconds. Each check prints its value, the reference, the error and the
tolerance.

    python frontend/checks/engine_results_check.py"""''', '''microphone. Starts its own engine with both streams in shared mode, talks to it directly (no gateway), and stops it with
the SHUTDOWN command. Plays sound for about 20 seconds; with --silent the engine opens no output, nothing is played, and
only the comparisons with the reference code run. Each check prints its value, the reference, the error and the
tolerance.

    python frontend/checks/engine_results_check.py [--silent]"""''')
rep('''def run(rig):''', '''def run(rig, silent):''')
rep('''    print("tone, edge trigger and generator trigger")''', '''    if silent:
        return
    print("tone, edge trigger and generator trigger")''')
rep('''def main():
    bindir = engine_bin()''', '''def main():
    silent = "--silent" in sys.argv[1:]
    bindir = engine_bin()''')
rep('''    eng = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,''',
    '''    eargs = ["--capture-shared", "--no-render"] if silent else ["--capture-shared", "--render-shared"]
    eng = subprocess.Popen([str(bindir / "engine.exe")] + eargs, stdout=elog,''')
rep('''        run(Rig(e, res, stream))''', '''        run(Rig(e, res, stream), silent)''')
p.write_text(s, encoding="utf-8")
print("silent option added")
