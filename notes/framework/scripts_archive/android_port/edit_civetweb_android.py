"""Leaves CivetWeb's run_as_user out of the Android build (a local change of gateway/third_party/civetweb/civetweb.c,
recorded in gateway/README.md, "CivetWeb"): set_uid_option and its call in mg_start, which would call setgid, setgroups
and setuid, functions of system calls that Android's seccomp filter forbids to apps (framework_plan.md, Section
159.27). The gateway never sets run_as_user, and an app cannot change its user, so on Android the code could only put
those three names among libgateway.so's imports. Both guards gain !defined(__ANDROID__); every other platform builds
as before. Each edit is an exact text that must occur once; writes nothing unless both are found; keeps the files'
line endings. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

EDITS = {
    "gateway/third_party/civetweb/civetweb.c": [
        ("""#if !defined(_WIN32) && !defined(__ZEPHYR__)
static int
set_uid_option(struct mg_context *phys_ctx)
""", """/* Local change of the sound-card gateway: no run_as_user on Android, where an app cannot change its user and the
 * seccomp filter forbids setgid, setgroups and setuid to apps (gateway/README.md, "CivetWeb"). */
#if !defined(_WIN32) && !defined(__ZEPHYR__) && !defined(__ANDROID__)
static int
set_uid_option(struct mg_context *phys_ctx)
"""),
        ("""#if !defined(_WIN32) && !defined(__ZEPHYR__)
	if (!set_uid_option(ctx)) {
""", """	/* Local change of the sound-card gateway: no run_as_user on Android (set_uid_option, above). */
#if !defined(_WIN32) && !defined(__ZEPHYR__) && !defined(__ANDROID__)
	if (!set_uid_option(ctx)) {
"""),
    ],
    "gateway/README.md": [
        ("""`third_party/civetweb` is CivetWeb 1.16 (MIT licence, its `LICENSE.md` beside it) with one local change: the option
`tcp_notsent_lowat`, which `accept_new_connection` in `civetweb.c` sets on every accepted connection, after
`tcp_nodelay` (a block marked "Local change of the sound-card gateway", the option's line in `config_options` and its
entry in the enum before it). A number of bytes above 0 sets TCP_NOTSENT_LOWAT where the system has it (Linux, macOS)
and the send buffer's size (SO_SNDBUF) elsewhere (Windows); no value or 0 leaves the system's own. The gateway passes
`--tcp-unsent` to it. A newer CivetWeb needs the change made again. CivetWeb is built with `USE_IPV6`, which builds in
its IPv6 listening; the gateway uses it only when asked (`--ipv6`, or an IPv6 address in `--host`;
`src/listen_address.h` writes CivetWeb's `listening_ports` from the two options).
""", """`third_party/civetweb` is CivetWeb 1.16 (MIT licence, its `LICENSE.md` beside it) with two local changes. The first is
the option `tcp_notsent_lowat`, which `accept_new_connection` in `civetweb.c` sets on every accepted connection, after
`tcp_nodelay` (a block marked "Local change of the sound-card gateway", the option's line in `config_options` and its
entry in the enum before it). A number of bytes above 0 sets TCP_NOTSENT_LOWAT where the system has it (Linux, macOS)
and the send buffer's size (SO_SNDBUF) elsewhere (Windows); no value or 0 leaves the system's own. The gateway passes
`--tcp-unsent` to it. The second leaves CivetWeb's `run_as_user` out of the Android build: `set_uid_option` and its
call in `mg_start` (each guard marked "Local change of the sound-card gateway") would call `setgid`, `setgroups` and
`setuid`, whose system calls Android's seccomp filter forbids to apps (notes/framework/framework_plan.md, Section
159.27); the gateway never sets `run_as_user`, and an app cannot change its user. A newer CivetWeb needs both changes
made again. CivetWeb is built with `USE_IPV6`, which builds in its IPv6 listening; the gateway uses it only when asked
(`--ipv6`, or an IPv6 address in `--host`; `src/listen_address.h` writes CivetWeb's `listening_ports` from the two
options).
"""),
    ],
}


def main():
    staged = {}
    for rel, edits in EDITS.items():
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        t = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = t.count(old)
            if n != 1:
                sys.exit(f"{rel}: a text to change occurs {n} times, nothing written:\n{old[:200]}")
            t = t.replace(old, new)
        staged[rel] = (path, t.replace("\n", nl))
    for rel, (path, text) in staged.items():
        path.write_bytes(text.encode("utf-8"))
        print(f"{rel}: edited")


if __name__ == "__main__":
    main()
