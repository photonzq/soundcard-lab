"""interfaces.md (the `record` state's estimate, Section 15.5's file-size paragraph) and framework_plan.md Section 41.6:
the Record panel's file-size warning, the refusal of a recording past the limit, and the RF64 note. Run from the
repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, s.count(o), o[:80]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/interfaces.md", [
("""`estimate` (`bytes_per_s`, the data rate $R$ of the streams chosen or null while one is not open; `streams`, per stream `rate`, `channels`, `bytes_per_s`; `free_bytes` of the folder's disk;""",
 """`estimate` (`bytes_per_s`, the data rate $R$ of the streams chosen or null while one is not open; `streams`, per stream `rate`, `channels`, `bytes_per_s`, `file_seconds` (the seconds of that stream until its sample file reaches the folder's file-size limit, null when the file system has none) and `wav_seconds` (until it passes the WAV export's limit, after which the export writes RF64); `free_bytes` of the folder's disk; `file_limit_bytes` (the largest file the folder's file system holds, $2^{32} - 1$ on FAT, or null) and `file_system` (its name where known: `FAT32` and the other FAT names on Windows, `FAT` or `exFAT` on Linux, or null);"""),
("""works as of any other. A stream of the same recorder that has not failed goes on, the process exits when its last
stream has ended, and the engine, the gateway and other recorders are not affected (plan Section 41.6). A WAV is not
written during a recording, only by an export afterwards, which chooses RF64 past the WAV's limit.""",
 """works as of any other. A stream of the same recorder that has not failed goes on, the process exits when its last
stream has ended, and the engine, the gateway and other recorders are not affected (plan Section 41.6). A WAV is not
written during a recording, only by an export afterwards, which chooses RF64 past the WAV's limit.

**The file-size limit, before a recording.** The gateway finds the folder's file-size limit from the folder or its
nearest existing parent: on Windows from the volume's file system name (FAT, FAT12, FAT16 and FAT32 hold at most
$2^{32} - 1$ bytes; Windows also reports Google Drive's virtual drive as FAT32, and it counts as FAT32), on Linux from
`pathconf(_PC_FILESIZEBITS)` (32 bits on vfat, 64 on ext4, btrfs, ZFS, exFAT and NTFS). The state gives it in the
estimate (Section 8, `record`), with each stream's time to it,

$$t_\\mathrm{file} = \\frac{\\lfloor (2^{32} - 1) / (4\\,n) \\rfloor}{f_s},$$

for $n$ channels at the rate $f_s$, 11 185 s = 3.1 h for a stereo stream at 48 kHz. A recording with a length or a
size limit whose sample file would pass it, counting its start in the past, is refused at `start` before any folder is
made, with the stream, the size it would write and the limit named; one without a length starts and stops there with a
write error. The Record panel shows it on the estimate's third line, whose room is always kept: the stream whose file
reaches the limit first, in the caution colour, with the time to it, or for a recording that would be refused, "Too
long … not started". With the WAV export chosen and no such limit, the same line notes when the export becomes RF64,
past $\\lfloor (2^{32} - 1 - 50)/(4\\,n) \\rfloor / f_s$ (the 50 bytes of the WAV's header), not in the caution colour."""),
])

patch("notes/framework/framework_plan.md", [(
"""above is of that version. The behaviour is the contract's (interfaces.md, Section 15.5, "A write that fails").
""",
"""above is of that version. The behaviour is the contract's (interfaces.md, Section 15.5, "A write that fails").

The Record panel now says so before a recording starts (interfaces.md, Section 15.5, "The file-size limit, before a
recording"; the user's choices: a warning on a third estimate line, a recording with a length past the limit refused,
Google Drive's drive treated as the FAT32 it reports, and a note when the WAV export becomes RF64). Its live check
(`scripts_archive/recorder_limit/file_limit_live_check.py`) passed 11 of 11 on each system: on Windows against a folder on
Google Drive (reported FAT32) and one on C: (NTFS), on Linux against `/boot/efi` (vfat) and the home folder (ZFS); in each,
the limit and each stream's time to it, 11 185 s for a stereo stream at 48 kHz, and a recording of 3.5 h on the FAT
folder refused with no folder made.
""")])
