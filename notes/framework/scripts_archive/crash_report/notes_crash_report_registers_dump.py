"""interfaces.md Section 38: the registers in every report and the opt-in dump (SCM_CRASH_DUMP on Windows; on Linux the
system's core file), with the reports' examples; Section 38.1: finding a frame in a disassembler (the module's base and
the offset, return addresses, Linux's signal address against rip); packaging/README-windows.txt: a paragraph on crashes
and the dump; the archive README's rows. interfaces.md and the archive README are edited in their committed text and
in the working file alike, so that another session's uncommitted edits elsewhere in them stay. Arguments: the
repository root and a folder for the committed texts' new versions."""
import subprocess
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

IFACE = [
    ("""in the recording folder, the gateway's and the engine's go where they are started. A Windows report reads

```
crash: exception 0xC0000005 at 00007FF621EB17E2, thread 6404
crash: writing address 0000000000000000
  #0  crash_report_check.exe+0x17e2
  #1  crash_report_check.exe+0x376f
  #2  KERNEL32.DLL+0x2dda7 BaseThreadInitThunk+0x17
  #3  ntdll.dll+0x7ee4c RtlUserThreadStart+0x2c
```

and a Linux one `crash: signal 11 (SIGSEGV), address 0x0` followed by lines such as
`./crash_report_check(+0x1bb3)[0x5be64ee21bb3]`. Check: `gateway/checks/crash_report_check.cpp` runs a copy of itself
that writes through a null pointer and reads that copy's error output (checked on Windows and on the Linux machine).""",
     """in the recording folder, the gateway's and the engine's go where they are started. Every report gives the registers
at the crash, four to a line, from the context the system saved (x86-64: rax to r15, rip and the flags; ARM64: x0 to
x28, fp, lr, sp, pc and the status), also after a stack overflow on Windows. A Windows report reads

```
crash: exception 0xC0000005 at 00007FF6668273E7, thread 3936
crash: writing address 0000000000000000
crash: rax 0000000000000000  rbx 0000028326FA0D90  rcx 0000000000000000  rdx 0000028326DF0000
crash: rsi 0000000000000000  rdi 0000000000000000  rbp 000000EBD80FF480  rsp 000000EBD80FF380
crash: r8  7FFFFFFFFFFFFFFC  r9  0000000000000002  r10 0000000000000014  r11 0000028326FA1401
crash: r12 0000000000000000  r13 0000000000000000  r14 0000000000000000  r15 0000000000000000
crash: rip 00007FF6668273E7  efl 0000000000010202
  #0  crash_report_check.exe+0x73e7
  #1  crash_report_check.exe+0xe8df
  #2  KERNEL32.DLL+0x2dda7 BaseThreadInitThunk+0x17
  #3  ntdll.dll+0x7ee4c RtlUserThreadStart+0x2c
```

and a Linux one `crash: signal 11 (SIGSEGV), address 0x0`, the registers in lower-case hexadecimal, and lines such as
`./crash_report_check(+0x1b264)[0x5575a36fc264]`.

**The dump, opt-in (the user's choice).** On Windows, when the environment variable `SCM_CRASH_DUMP` names a folder as
the program starts, a crash also writes a minidump there, `PROGRAM-YYYYMMDD-HHMMSS-PID.dmp`: every thread's registers and
stack and the list of loaded modules (`MiniDumpNormal` with the threads' information), about 1 MB, which a debugger
opens with the same build's program and no symbols. The report names the file ("crash: dump written to …", or "crash:
no dump, error 0x…, writing …"). A thread made at the start waits for the crash and writes the dump, so a crashed thread,
even one whose stack overflowed, needs no stack for it, and the crash then ends with its own exit code as without the
dump. Without the variable, the default, nothing waits and nothing is written. The variable reaches the engine, the
gateway and every recorder the gateway starts, since each inherits the environment it is started with. On Linux the
variable does nothing: the system makes a core file when the core-size limit allows it (`ulimit -c unlimited` in the
shell that starts the program; where the file lands is the system's setting, on Ubuntu apport's).

Check: `gateway/checks/crash_report_check.cpp` runs copies of itself that crash on purpose and reads their error
output: the exception or signal, the registers (rip equal to the crash's address on Windows, and to the faulting
frame's address on Linux), the frames and the endings; on Windows also the dumps with and without the variable, each
read back for its exception code, threads and modules (checked on Windows and on the Linux machine)."""),
    ("""changing the program. An offset holds only for the build that reported it, and a function the compiler inlined shows as
the one it was inlined into.""",
     """changing the program. An offset holds only for the build that reported it, and a function the compiler inlined shows as
the one it was inlined into.

**Finding a frame in a disassembler.** On Windows the program's base is random at every start (address space layout
randomisation), so the absolute addresses differ from run to run while module and offset stay. A disassembler that loads
the program at its preferred base, 0x140000000 for the release programs (`dumpbin /headers`, "image base"), shows frame
`+0x1531` at 0x140001531: in the test program `mov dword ptr [rax],1`, the write through the null pointer, with rax 0
in the registers. Frame #0 is the faulting instruction; every later frame is a return address, the instruction after a
call, so the call itself is the instruction before it (`+0x1719` followed `call` at `+0x1714`). On Linux the first line's
address is the one the program accessed (for SIGSEGV and SIGBUS; for SIGFPE and SIGILL the instruction), and the
instruction is rip in the registers and the third frame line; the programs are position-independent, so the frame's
offset is also its address in the file (`objdump -d --start-address=…` or gdb's `disassemble` on the program)."""),
]

ROWS = [
    "| `crash_report/edit_check_registers_dump.py` | `crash_report_check.cpp`: the registers in every report (rip against the crash's address and the faulting frame's) and the opt-in dump with and without `SCM_CRASH_DUMP`. Argument: the folder of the sources. | Historical |",
    "| `crash_report/edit_check_dump_streams.py` | `crash_report_check.cpp`: each dump read back for its exception code, threads and modules. Argument: the folder of the sources. | Historical |",
    "| `crash_report/edit_check_dump_wording.py` | `crash_report_check.cpp`: the dump's absence tested by the report's own lines, not the word the Linux shell prints for a crashed copy. Argument: the folder of the sources. | Historical |",
    "| `crash_report/notes_crash_report_registers_dump.py` | `interfaces.md` Sections 38 and 38.1 (registers, the opt-in dump, finding a frame in a disassembler), `packaging/README-windows.txt` and these rows. Arguments: the repository root and a folder for the committed texts' new versions. | `interfaces.md` |",
]

README_WIN = ("""If Windows warns about the program""", """If a program crashes
  The engine, the gateway and the recorder write a short report on a crash: the error, the registers and each frame
  of the stack as program and offset. The engine's and the gateway's go to the launcher's window (start
  soundcardlab.exe from a console window, or with its output in a file, to keep them); the recorder's go into its log
  in the recording folder. To have a crash also write a dump file for a debugger, set the variable SCM_CRASH_DUMP to a
  folder before starting, for example in PowerShell:  $env:SCM_CRASH_DUMP = "$HOME\\crash-dumps"; .\\soundcardlab.exe

If Windows warns about the program""")


def head_text(rel):
    return subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True, check=True).stdout.decode("utf-8")


def fix_iface(s):
    for a, b in IFACE:
        assert s.count(a) == 1, a[:70]
        s = s.replace(a, b)
    return s


def add_rows(s):
    lines = s.split("\n")
    k = [i for i, l in enumerate(lines) if l.startswith("| `crash_report/notes_crash_report_fixes.py` |")]
    assert len(k) == 1
    return "\n".join(lines[:k[0] + 1] + ROWS + lines[k[0] + 1:])


def fix_readme(s):
    a, b = README_WIN
    assert s.count(a) == 1
    return s.replace(a, b)


for rel, fn, name in (("notes/framework/interfaces.md", fix_iface, "interfaces.md"),
                      ("notes/framework/scripts_archive/README.md", add_rows, "README.md"),
                      ("packaging/README-windows.txt", fix_readme, "README-windows.txt")):
    (out / name).write_bytes(fn(head_text(rel)).encode("utf-8"))
    p = root / rel
    work = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in work
    w = fn(work.replace("\r\n", "\n"))
    p.write_bytes((w.replace("\n", "\r\n") if crlf else w).encode("utf-8"))
print("ok")
