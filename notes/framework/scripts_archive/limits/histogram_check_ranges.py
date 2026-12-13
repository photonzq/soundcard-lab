"""The histogram's settings checks after its bins and time lost their caps (plan Section 57): 100 and 8192 bins and the
last 5 s are now accepted; no bins, a time below 0 and blocks over the memory guard are refused; an hour keeps 100
blocks of 36 s. Run once from the repository's root."""
from pathlib import Path

p = Path("gateway/checks/histogram_check.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
a = '''        check("bins 100, not a power of two (1 = refused)", hist_init(&h, 1, 100, -1, 1, 0, 48000) ? 0 : 1, 1, 0);
        check("bins 8192, too many", hist_init(&h, 1, 8192, -1, 1, 0, 48000) ? 0 : 1, 1, 0);'''
b = '''        check("no bins (1 = refused)", hist_init(&h, 1, 0, -1, 1, 0, 48000) ? 0 : 1, 1, 0);'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        check("the last 5 s", hist_init(&h, 1, 256, -1, 1, 5, 48000) ? 0 : 1, 1, 0);
        check("good settings accepted (1 = accepted)", hist_init(&h, 1, 256, -1, 1, 10, 48000) ? 1 : 0, 1, 0);
    }'''
b = '''        check("a time below 0 s", hist_init(&h, 1, 256, -1, 1, -1, 48000) ? 0 : 1, 1, 0);
        check("65536 bins over a day on 16 channels: blocks over 512 MB", hist_init(&h, 16, 65536, -1, 1, 86400, 48000)
              ? 0 : 1, 1, 0);
        check("good settings accepted (1 = accepted)", hist_init(&h, 1, 256, -1, 1, 10, 48000) ? 1 : 0, 1, 0);
    }

    std::printf("any number of bins and any time (plan Section 57)\\n");
    {
        HistAccum h;
        check("100 bins, not a power of two (1 = accepted)", hist_init(&h, 1, 100, -1, 1, 0, 48000) ? 1 : 0, 1, 0);
        check("8192 bins (1 = accepted)", hist_init(&h, 1, 8192, -1, 1, 0, 48000) ? 1 : 0, 1, 0);
        check("the last 5 s (1 = accepted)", hist_init(&h, 1, 256, -1, 1, 5, 48000) ? 1 : 0, 1, 0);
        check("  its blocks: 50 of 0.1 s", static_cast<double>(h.ring.size()), 50, 0);
        check("the last hour (1 = accepted)", hist_init(&h, 2, 1024, -1, 1, 3600, 48000) ? 1 : 0, 1, 0);
        check("  its blocks: 100", static_cast<double>(h.ring.size()), 100, 0);
        check("  each 36 s long (frames)", static_cast<double>(h.block_frames), 36.0 * 48000, 0);
    }'''
assert s.count(a) == 1
s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
