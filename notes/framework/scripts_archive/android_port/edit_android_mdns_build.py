"""One-off edit, kept in the archive (plan Section 159.37): the Android build announces the gateway through the app.
The Android preset no longer switches SCM_MDNS off; gateway/CMakeLists.txt looks for Avahi's headers on Linux only and
says on Android that the app announces; build_android.sh's comment says so; and net_addresses.cpp walks the netlink
messages without NLMSG_OK, whose comparison of an unsigned length with an int clang warns of. Writes nothing unless
every anchor occurs once. Run from the repository root."""
import sys
from pathlib import Path

EDITS = {
    "gateway/CMakePresets.json": [
        ('''        "SCM_MDNS": "OFF",
        "GATEWAY_HDF5": "OFF",''', '''        "GATEWAY_HDF5": "OFF",'''),
    ],
    "gateway/CMakeLists.txt": [
        ('''    if(SCM_MDNS)
        find_path(AVAHI_CLIENT_INCLUDE_DIR avahi-client/client.h)
    endif()
    if(SCM_MDNS AND AVAHI_CLIENT_INCLUDE_DIR)''',
         '''    # On Android the app announces the gateway through NsdManager (src/announce_android.cpp; framework_plan.md,
    # Section 159.37), and Avahi has no part.
    if(SCM_MDNS AND NOT ANDROID)
        find_path(AVAHI_CLIENT_INCLUDE_DIR avahi-client/client.h)
    endif()
    if(SCM_MDNS AND ANDROID)
        message(STATUS "mDNS: through the app (NsdManager)")
    elseif(SCM_MDNS AND AVAHI_CLIENT_INCLUDE_DIR)'''),
    ],
    "build_android.sh": [
        ('''# 159.34; raw, WAV and RF64 recordings), and so does the mDNS announcement.''',
         '''# 159.34; raw, WAV and RF64 recordings). The mDNS announcement goes through the app, which registers the gateway's
# request with Android's responder (Section 159.37).'''),
    ],
    "gateway/src/net_addresses.cpp": [
        ('''        int left = static_cast<int>(n);
        for (const nlmsghdr* h = reinterpret_cast<const nlmsghdr*>(buf); NLMSG_OK(h, left); h = NLMSG_NEXT(h, left)) {
            if (h->nlmsg_type == NLMSG_DONE || h->nlmsg_type == NLMSG_ERROR) {''',
         '''        const size_t got = static_cast<size_t>(n);
        for (size_t off = 0; off + sizeof(nlmsghdr) <= got;) {
            const nlmsghdr* h = reinterpret_cast<const nlmsghdr*>(buf + off);
            if (h->nlmsg_len < sizeof(nlmsghdr) || h->nlmsg_len > got - off) break;
            off += NLMSG_ALIGN(h->nlmsg_len);
            if (h->nlmsg_type == NLMSG_DONE || h->nlmsg_type == NLMSG_ERROR) {'''),
    ],
}

texts = {}
for name, edits in EDITS.items():
    p = Path(name)
    t = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in t else "\n"
    s = t.replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{name}: anchor not found once: {old[:60]}")
        s = s.replace(old, new)
    texts[p] = s.replace("\n", nl)
for p, s in texts.items():
    p.write_bytes(s.encode("utf-8"))
print("edited:", ", ".join(str(p) for p in texts))
