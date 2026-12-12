"""The package READMEs (packaging/README-windows.txt, README-linux.txt): a part on opening the page from another
device (--host 0.0.0.0, the gateway asking for no password, the SSH tunnel as the safer way); the Linux README gets
--host in its options for the first time. Argument: the repository root. Stops if a passage is not found once.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: passage not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("packaging/README-windows.txt", [
    ("""  The page can also be opened from another computer or a phone on the same network with --host 0.0.0.0; Windows then
  asks once whether to let the gateway through its firewall.
""",
     """Opening the page from another device
  soundcardlab.exe --host 0.0.0.0 lets other computers and phones on the network open the page at
  http://<this computer's address>:8765/; Windows then asks once whether to let the gateway through its firewall.
  The gateway asks for no password, so everyone on that network can then control the instrument and what it plays:
  use it on a trusted network only. Where this computer runs an SSH server, a tunnel is safer and needs no --host:
  on the other computer run
    ssh -L 8765:127.0.0.1:8765 <user>@<this computer>
  and open http://127.0.0.1:8765/ there.
"""),
])

edit("packaging/README-linux.txt", [
    ("""  ./soundcardlab --port 8766            another port for the page
""",
     """  ./soundcardlab --port 8766            another port for the page
  ./soundcardlab --host 0.0.0.0         the page open to other devices on the network (see below)
"""),
    ("""Stopping
  Press Ctrl+C in the terminal, or close it.""",
     """Opening the page from another device
  With --host 0.0.0.0 other computers and phones on the network open the page at
  http://<this computer's address>:8765/ (a firewall may need port 8765 opened). The gateway asks for no password, so
  everyone on that network can then control the instrument and what it plays: use it on a trusted network only. An
  SSH tunnel is safer and needs no --host: on the other computer run
    ssh -L 8765:127.0.0.1:8765 <user>@<this computer>
  and open http://127.0.0.1:8765/ there.

Stopping
  Press Ctrl+C in the terminal, or close it."""),
])

# Applied by hand afterwards: README-windows.txt lists "soundcardlab.exe --host 0.0.0.0" among its options, after
# --port, pointing to the part above.
