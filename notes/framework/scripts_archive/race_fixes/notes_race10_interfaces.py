"""interfaces.md after RACE-10 (race_audit.md): the command protocol's step 2 reserves a record by compare-and-swap while
the ring has room, the helper library's table gains scm_cas_u64 and version 2, and Section 7.1's list of the client's
read-modify-write operations names it.
Usage: python notes_race10_interfaces.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/interfaces.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def once(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} matches for {old[:70]!r}")
    s = s.replace(old, new)


once("2. To send a command, the client waits until `reserved_count - done_count` is below `record_capacity`, reserves record\n"
     "   number $i$ with one atomic fetch-and-add on `reserved_count`, writes the record in slot $i \\bmod$ `record_capacity`\n"
     "   with `seq` = 0 and `status` = 0, and then stores `seq` = $i + 1$ with release ordering.\n",
     "2. To send a command, the client reserves record number $i$ by changing `reserved_count` from $i$ to $i + 1$ with one\n"
     "   compare-and-swap, made only while $i$ - `done_count` is below `record_capacity` and repeated until it succeeds;\n"
     "   it then writes the record in slot $i \\bmod$ `record_capacity` with `seq` = 0 and `status` = 0, and stores `seq` =\n"
     "   $i + 1$ with release ordering. A check of the room followed by a separate fetch-and-add would let two clients\n"
     "   that both found one record free take the record the engine is executing (race_audit.md, RACE-10).\n")
once("| `int scm_cas_u32(void* p, uint32_t expected, uint32_t desired)` | Compare-and-swap, returns 1 on success |\n",
     "| `int scm_cas_u32(void* p, uint32_t expected, uint32_t desired)` | Compare-and-swap, returns 1 on success |\n"
     "| `int scm_cas_u64(void* p, uint64_t expected, uint64_t desired)` | Compare-and-swap, returns 1 on success (version 2) |\n")
once("| `uint32_t scm_abi_version(void)` | Version of this table of functions (1) |\n",
     "| `uint32_t scm_abi_version(void)` | Version of this table of functions (2; the client requires it) |\n")
once("3. two read-modify-write operations on words that several clients write: reserving a command record (fetch-and-add on\n"
     "   `reserved_count`) and claiming a client slot (compare-and-swap on `in_use`), and the heartbeat, which today is a\n"
     "   fetch-and-add although only its client writes it;\n",
     "3. two read-modify-write operations on words that several clients write: reserving a command record (compare-and-swap\n"
     "   on `reserved_count`, `scm_cas_u64`) and claiming a client slot (compare-and-swap on `in_use`), and the heartbeat,\n"
     "   which today is a fetch-and-add although only its client writes it;\n")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: RACE-10's protocol and helper library")
