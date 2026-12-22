"""The commits of plan Section 130 on main, one per fix and one for the notes, through a private index, so that the
shared index and the other sessions' changes in the working tree stay as they are:

  fix1   a change made with no input stream drops the designs it touches (calibration.cpp), with checks 6g (a);
  fix2   the unity input of an FRA ratio cannot be changed alone (calibration.cpp), with checks 6g (b) and the changed
         refusal check of 6f;
  fix3   a lone Match reference matches itself (calibration_calc.h/.cpp, calibration.cpp), with checks 6g (c);
  notes  plan Section 130, interfaces.md, Figures 391 to 394, the scripts, the README rows and the git-ignore line.

A fix's files are the final working files (LF line ends, checked for NUL bytes) with the hunks of the later fixes
taken out (REVERT); taking out that fix's own hunks too must give HEAD's text, which checks both that the hunks are
exact and that no one else changed the file. The plan, the README and .gitignore, which other sessions edit too, are
built from HEAD's text by insert_section130.py; interfaces.md is the working file, checked to hold no other change than
this work's three paragraphs. The identity is the repository's own (git config).

  prepare fix1|fix2|fix3|notes   writes the tree on HEAD and prints it with the diff's files
  finish fix1|fix2|fix3|notes T  commits tree T on the HEAD it was built from, moves main only from that HEAD, gives
                                 the shared index the new blobs for these paths alone, and checks every committed blob

Run from the repository root.
"""
import difflib
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CF = "notes/framework/scripts_archive/calibration_fixes/"
CPP = "gateway/src/calibration.cpp"
CALC = "gateway/src/calibration_calc.cpp"
CALCH = "gateway/src/calibration_calc.h"
CHK = "gateway/checks/calibration_check.cpp"
CODE = [CPP, CALC, CALCH, CHK]
END = ('        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");\n    }\n\n'
       '    calibration_set_test_env(nullptr);')


def cut(text, start, end_marker):
    """Text without the stretch from the newline before `start` up to `end_marker`."""
    s = text.index("\n" + start)
    e = text.index(end_marker, s)
    return text[:s] + "\n" + text[e:] if text[s - 1] != "\n" else text[:s] + text[e:]


def swap(text, new, old):
    if text.count(new) != 1:
        raise SystemExit(f"hunk not found once: {new[:70]!r}")
    return text.replace(new, old)


# ---- fix 1 -----------------------------------------------------------------------------------------------------
F1_RELOAD_OLD = '    if (parts.empty()) parts = "no curves";\n'
F1_RELOAD_NEW = '''    if (parts.empty()) {
        bool any_curve = false;
        for (const auto& e : g_cal.inputs) any_curve = any_curve || e.has_curve;
        // With no input stream there is no rate to design at, so an input's equaliser follows when a stream opens.
        parts = !any_curve             ? "no curves"
                : current_fs() <= 0.0 ? "the equalisers are designed when an input stream opens"
                                      : "no equaliser in force";
    }
'''
F1_FIT_OLD = "    if (fs_now <= 0.0 || chs.empty()) return true;\n"
F1_FIT_START = "    if (chs.empty()) return true;\n    if (fs_now <= 0.0) {\n"
F1_FIT_END = "        return true;\n    }\n    const std::string& mode = file.comp_mode;\n"
CHK_HELPER_START = "// A number of an input's curve in the state (calibration.inputs[].curve.<key>): NaN when it is null or absent.\n"
CHK_HELPER_END = "// The reply to the last request (the state's calibration.message).\n"

# ---- fix 2 -----------------------------------------------------------------------------------------------------
F2_UNITY_START = "// The input whose FRA ratio the curve on ch is the unity reference of, or -1."
F2_UNITY_END = "// A two-input FRA measures a ratio."
F2_PREP = '''    // Every path that gives ch a new curve (curve_preview, curve_from_fra, curve_csv) comes through here.
    if (const std::string why = unity_refusal(file, ch); !why.empty()) {
        *err = why;
        return false;
    }
'''
F2_CLEAR = '''            // Clearing the unity reference alone would free ch for a curve of its own while the ratio stays.
            if (const std::string why = unity_refusal(next, ch); !why.empty()) {
                *err = why;
                return false;
            }
'''
F2_6F_OLD = '''        check_bool("ratio cannot overwrite the other input's measured curve",
                   cal_message().find("already has a curve") != std::string::npos, true);
'''
F2_6F_NEW = '''        // Input 1 is now the unity reference of input 2's ratio, so the refusal names that pair (plan Section 130.2).
        check_bool("ratio cannot overwrite the unity reference of the other input's ratio",
                   cal_message().find("input 1 holds the unity reference of input 2's FRA ratio") != std::string::npos,
                   true);
'''

# ---- fix 3 -----------------------------------------------------------------------------------------------------
F3_CALLER_OLD = '''                // A lone reference already matches itself, including the phase of its gain EQ.
                opts.phase_ref = "match";
                opts.ref_points = &curve.points;
                opts.fixed_common_delay_samples = 0.0;
'''
F3_CALLER_NEW = '''                // A lone reference already matches itself, including the phase of its gain EQ: no all-pass
                // section, no added delay (cal_design_equaliser_ex, ref_is_self).
                opts.phase_ref = "match";
                opts.ref_is_self = true;
'''
F3_H = '''    // The curve is the Match reference itself and no other input is fitted with it: its phase target is its own phase
    // with its gain sections' phase, so it gets no all-pass section, no added delay and no sections held back for them.
    bool ref_is_self = false;
'''
F3_CAP_OLD = "        const int mag_cap = (do_phase && max_sections >= 6) ? max_sections - 2 : max_sections;\n"
F3_CAP_NEW = '''        // Two sections are held back for the all-pass stage, except for a reference that matches itself.
        const bool hold_back = do_phase && !opts.ref_is_self && max_sections >= 6;
        const int mag_cap = hold_back ? max_sections - 2 : max_sections;
'''
F3_SELF_START = "        } else if (opts.ref_is_self) {\n"
F3_SELF_END = "        } else {\n            const int ap_budget"
F3_REF_OLD = "                if (!rc_f.empty()) phi_ref_f = std::move(rc_f);\n"
F3_REF_START = "                if (!rc_f.empty()) {\n                    // The reference's compensated phase"
F3_REF_END = "            for (size_t i = 0; i < f.size(); ++i) {\n                const double wn = 2.0 * kPi * f[i] / fs;\n"


def revert(fix, path, text):
    """`text` with fix `fix`'s hunks of `path` taken out."""
    if fix == 3:
        if path == CPP:
            return swap(text, F3_CALLER_NEW, F3_CALLER_OLD)
        if path == CALCH:
            return swap(text, F3_H, "")
        if path == CALC:
            text = swap(text, F3_CAP_NEW, F3_CAP_OLD)
            s = text.index(F3_SELF_START)
            text = text[:s] + text[text.index(F3_SELF_END, s):]
            s = text.index(F3_REF_START)
            e = text.index(F3_REF_END, s)
            return text[:s] + F3_REF_OLD + "            }\n" + text[e:]
        if path == CHK:
            return cut(text, "        // (c) A lone Match reference", END)
    if fix == 2:
        if path == CPP:
            s = text.index(F2_UNITY_START)
            text = text[:s] + text[text.index(F2_UNITY_END, s):]
            return swap(swap(text, F2_PREP, ""), F2_CLEAR, "")
        if path == CHK:
            return swap(cut(text, "        // (b) The unity reference", END), F2_6F_NEW, F2_6F_OLD)
    if fix == 1:
        if path == CPP:
            text = swap(text, F1_RELOAD_NEW, F1_RELOAD_OLD)
            s = text.index(F1_FIT_START)
            e = text.index(F1_FIT_END, s) + len("        return true;\n    }\n")
            return text[:s] + F1_FIT_OLD + text[e:]
        if path == CHK:
            s = text.index(CHK_HELPER_START)
            text = text[:s] + text[text.index(CHK_HELPER_END, s):]
            return cut(text, "        // 6g. Calibration defects", END)
    return text


def stage(path, k):
    """The file as fix k leaves it: the final text with the fixes after k taken out."""
    text = lf(pathlib.Path(path).read_bytes()).decode("utf-8")
    for fix in range(3, k, -1):
        text = revert(fix, path, text)
    return text


GROUPS = {"fix1": 1, "fix2": 2, "fix3": 3}
INTERFACES = "notes/framework/interfaces.md"
NOTES = [INTERFACES] + [CF + n for n in """
build_one_check.ps1 old_code_check.ps1 phase_probe_patch.py linux_run_checks.sh fig_calibration_fix_flows.py
fig_lone_reference_target.py section130.md insert_section130.py commit_calibration_fixes.py""".split()]
BINARY = ["notes/framework/figures/" + n + ".png" for n in (
    "framework_calfix_no_stream_flow", "framework_calfix_unity_flow", "framework_calfix_lone_ref_flow",
    "framework_calfix_lone_ref_target")]
FROM_HEAD = ["notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md", ".gitignore"]
MSG = {
    "fix1": (
        "Calibration: a change made with no input stream no longer leaves the old equaliser running (plan Section "
        "130.1). With no stream fit_channels dropped nothing and designed nothing, and a design counted as stale only "
        "by its rate, so a stream reopened at the same rate ran, and Save wrote, the old sections under the new mode, "
        "tolerance or reference. Now the designs of the inputs the change touches are dropped and designed when a "
        "stream opens (cal_refresh_for_rate); the compensation's reply says so instead of \"no curves\". Checks: "
        "calibration_check 6g (a)\n"),
    "fix2": (
        "Calibration: the unity input of an FRA ratio can no longer be changed alone (plan Section 130.2). A curve of "
        "its own, a preview of one or a clear on the input that holds the unity reference of another input's ratio is "
        "refused, naming both inputs, while that input holds its curve: otherwise the ratio kept making the other "
        "input equal to this input's uncorrected response. Clearing the ratio's input removes both, as before. "
        "Checks: calibration_check 6g (b); the refusal check of 6f expects the new refusal\n"),
    "fix3": (
        "Calibration: a lone Match reference matches itself and gets no all-pass section (plan Section 130.3). Its "
        "target was built without its own gain sections (ref_sos_mag was set nowhere), so the all-pass stage was asked "
        "to cancel the gain sections' phase with no added delay: a falling tilt reported a false 14.15 deg error, a "
        "rising one got two needless sections. ref_is_self gives it Gain only's sections over the whole budget, no "
        "all-pass section and no delay; the reported Match target now includes the reference's gain sections when "
        "passed. Checks: calibration_check 6g (c)\n"),
    "notes": (
        "Plan Section 130: the three calibration defects found in the review, each derived and fixed as built "
        "(Eqs. 498 to 507, Tables 324 to 327, Figures 391 to 394), the checks on the old and the new code, the Linux "
        "run, and the review's other findings, open; interfaces.md Section 22 on the design with no stream, the "
        "unity input's refusal and the lone reference; the scripts in scripts_archive/calibration_fixes\n"),
}
STATE = pathlib.Path(".git") / "calibration_fixes_head"


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def head_text(head, path):
    return git("cat-file", "-p", f"{head}:{path}").decode("utf-8")


def wanted(group, head):
    want = {}
    if group in GROUPS:
        k = GROUPS[group]
        for path in CODE:
            mine = stage(path, k)
            before = revert(k, path, mine)
            if before != head_text(head, path):
                raise SystemExit(f"{path}: taking out fix {k} does not give HEAD's text")
            if mine != before:
                want[path] = mine.encode("utf-8")
        return want
    for path in CODE:
        if stage(path, 3) != head_text(head, path):
            raise SystemExit(f"{path}: commit the fixes first")
    want = {p: lf(pathlib.Path(p).read_bytes()) for p in NOTES}
    old = head_text(head, INTERFACES).splitlines()
    new = want[INTERFACES].decode("utf-8").splitlines()
    changes = [op for op in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if op[0] != "equal"]
    if len(changes) != 3:
        raise SystemExit(f"{INTERFACES}: {len(changes)} changed stretches against HEAD, not this work's 3")
    want.update({p: pathlib.Path(p).read_bytes() for p in BINARY})
    spec = importlib.util.spec_from_file_location("ins", HERE / "insert_section130.py")
    ins = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ins)
    for path in FROM_HEAD:
        want[path] = lf(ins.EDITS[path](head_text(head, path)).encode("utf-8"))
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def mode_of(path):
    return "100755" if path.endswith(".sh") else "100644"


def prepare(group):
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(group, head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"{mode_of(path)},{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(group, tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG[group].encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    want = wanted(group, head)
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        # The shared index follows main for these paths, so that a commit from it cannot undo this one.
        git("update-index", "--add", "--cacheinfo", f"{mode_of(path)},{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8], "; blobs checked:", len(want))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "prepare":
        prepare(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "finish":
        finish(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
