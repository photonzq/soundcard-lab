"""The E2x2's HID interface watched from a user-mode program on Windows (framework_plan.md, Section 66.5): as
hid_windows_probe.py, and while it reads it prints each register whose value changes, with the time since the start,
so that a control moved during the read shows (the mix knob's 11 01 did); at the end the frames by register with their
CRC check against [U1]. Nothing is written to the device. Windows only; plain Python with ctypes, no package.
Optional argument: seconds to read (default 3). Its output is the input of hid_watch_summary.py."""
import ctypes
import ctypes.wintypes as wt
import sys
import time

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
VIDPID, IFACE = "vid_152a&pid_8752", "mi_04"  # the path holds &rev_xxxx between them

setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
hid = ctypes.WinDLL("hid", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wt.DWORD),
                ("Reserved", ctypes.c_void_p)]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Size", wt.ULONG), ("VendorID", wt.USHORT), ("ProductID", wt.USHORT), ("VersionNumber", wt.USHORT)]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [("Usage", wt.USHORT), ("UsagePage", wt.USHORT), ("InputReportByteLength", wt.USHORT),
                ("OutputReportByteLength", wt.USHORT), ("FeatureReportByteLength", wt.USHORT),
                ("Reserved", wt.USHORT * 17), ("NumberLinkCollectionNodes", wt.USHORT),
                ("NumberInputButtonCaps", wt.USHORT), ("NumberInputValueCaps", wt.USHORT),
                ("NumberInputDataIndices", wt.USHORT), ("NumberOutputButtonCaps", wt.USHORT),
                ("NumberOutputValueCaps", wt.USHORT), ("NumberOutputDataIndices", wt.USHORT),
                ("NumberFeatureButtonCaps", wt.USHORT), ("NumberFeatureValueCaps", wt.USHORT),
                ("NumberFeatureDataIndices", wt.USHORT)]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p), ("Offset", wt.DWORD),
                ("OffsetHigh", wt.DWORD), ("hEvent", wt.HANDLE)]


DIGCF_PRESENT, DIGCF_DEVICEINTERFACE = 0x2, 0x10
GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
FILE_SHARE_READ, FILE_SHARE_WRITE = 0x1, 0x2
OPEN_EXISTING, FILE_FLAG_OVERLAPPED = 3, 0x40000000
INVALID_HANDLE = ctypes.c_void_p(-1).value
ERROR_IO_PENDING, WAIT_OBJECT_0, WAIT_TIMEOUT = 997, 0, 258

setupapi.SetupDiGetClassDevsW.restype = wt.HANDLE
setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD,
                                                 ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [wt.HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
                                                      ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
                                                      ctypes.c_void_p]
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wt.HANDLE]
k32.CreateFileW.restype = wt.HANDLE
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
k32.CreateEventW.restype = wt.HANDLE
k32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
k32.ReadFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED)]
k32.GetOverlappedResult.argtypes = [wt.HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wt.DWORD), wt.BOOL]
k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
k32.CancelIo.argtypes = [wt.HANDLE]
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.ResetEvent.argtypes = [wt.HANDLE]
hid.HidD_GetAttributes.argtypes = [wt.HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetPreparsedData.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidD_GetProductString.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetNumInputBuffers.argtypes = [wt.HANDLE, ctypes.POINTER(wt.ULONG)]


def crc16(data, init):
    """CRC-16 with the reflected polynomial 0xA001 from the initial value `init` (Section 66.2; hid_crc_check.py)."""
    c = init
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c


def hid_paths():
    g = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(g))
    info = setupapi.SetupDiGetClassDevsW(ctypes.byref(g), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    paths, i = [], 0
    while True:
        d = SP_DEVICE_INTERFACE_DATA()
        d.cbSize = ctypes.sizeof(d)
        if not setupapi.SetupDiEnumDeviceInterfaces(info, None, ctypes.byref(g), i, ctypes.byref(d)):
            break
        need = wt.DWORD()
        setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(d), None, 0, ctypes.byref(need), None)
        buf = ctypes.create_string_buffer(need.value)
        ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6  # cbSize
        if setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(d), buf, need, None, None):
            paths.append(ctypes.wstring_at(ctypes.addressof(buf) + 4))
        i += 1
    setupapi.SetupDiDestroyDeviceInfoList(info)
    return paths


def main():
    found = [p for p in hid_paths() if VIDPID in p.lower() and IFACE in p.lower()]
    print(f"HID collections of 152a:8752 interface 4: {len(found)}")
    for p in found:
        print(f"  {p}")
    if not found:
        return 1
    path = found[0]
    h = k32.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
                        FILE_FLAG_OVERLAPPED, None)
    if h == INVALID_HANDLE or h is None:
        print(f"open for reading and writing: refused, Windows error {ctypes.get_last_error()}")
        return 1
    print("open for reading and writing, shared, as an ordinary user: accepted")
    a = HIDD_ATTRIBUTES()
    a.Size = ctypes.sizeof(a)
    hid.HidD_GetAttributes(h, ctypes.byref(a))
    print(f"attributes: vendor {a.VendorID:04x}, product {a.ProductID:04x}, version {a.VersionNumber:04x}")
    s = ctypes.create_unicode_buffer(128)
    if hid.HidD_GetProductString(h, s, ctypes.sizeof(s)):
        print(f"product string: {s.value!r}")
    pp = ctypes.c_void_p()
    if hid.HidD_GetPreparsedData(h, ctypes.byref(pp)):
        c = HIDP_CAPS()
        hid.HidP_GetCaps(pp, ctypes.byref(c))
        print(f"collection: usage page 0x{c.UsagePage:04x}, usage 0x{c.Usage:04x}; report lengths with the report-ID "
              f"byte: input {c.InputReportByteLength}, output {c.OutputReportByteLength}, "
              f"feature {c.FeatureReportByteLength}; input value caps {c.NumberInputValueCaps}, "
              f"output value caps {c.NumberOutputValueCaps}")
        n_in = c.InputReportByteLength
        hid.HidD_FreePreparsedData(pp)
    else:
        n_in = 17
    nb = wt.ULONG()
    if hid.HidD_GetNumInputBuffers(h, ctypes.byref(nb)):
        print(f"input report buffers kept for this handle by the HID class driver: {nb.value}")
    # read input reports for SECONDS
    ev = k32.CreateEventW(None, True, False, None)
    buf = ctypes.create_string_buffer(n_in)
    count, nonzero, first = 0, 0, []
    tally = {}  # (group, parameter) -> [frames, values seen, CRC right by [U1]]
    last = {}  # (group, parameter) -> the last value, so that only changes are printed
    t0 = time.perf_counter()
    print(f"reading for {SECONDS:g} s: turn the knobs and press MON now", flush=True)
    t_end = time.perf_counter() + SECONDS
    while time.perf_counter() < t_end:
        ov = OVERLAPPED()
        ov.hEvent = ev
        k32.ResetEvent(ev)
        got = wt.DWORD()
        ok = k32.ReadFile(h, buf, n_in, ctypes.byref(got), ctypes.byref(ov))
        if not ok:
            if ctypes.get_last_error() != ERROR_IO_PENDING:
                print(f"read: Windows error {ctypes.get_last_error()}")
                break
            if k32.WaitForSingleObject(ev, 1000) != WAIT_OBJECT_0:
                k32.CancelIo(h)
                k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(got), True)
                print("read: no report within 1 s")
                break
            k32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(got), False)
        data = buf.raw[:got.value]
        count += 1
        f = data[1:16]  # the 15-byte frame after the report-ID byte
        if f[:5] == bytes([0x22, 0x33, 0x20, 0x01, 0x01]) and f[13:15] == bytes([0x66, 0x77]):
            key = (f[5], f[6])
            v = int.from_bytes(f[7:11], "big", signed=True)
            ok_crc = (crc16(f[0:11], 0) ^ 0x785A) == int.from_bytes(f[11:13], "big")
            if key != (0, 0) and last.get(key) != v:
                print(f"  t = {time.perf_counter() - t0:7.3f} s: {f[5]:02x} {f[6]:02x} = {v}"
                      f"{'' if key in last else '  (first)'}", flush=True)
            last[key] = v
            e = tally.setdefault(key, [0, set(), 0])
            e[0] += 1
            e[1].add(v)
            e[2] += ok_crc
        if any(data[1:]):
            nonzero += 1
            if len(first) < 5:
                first.append(data.hex(" "))
        elif count <= 2:
            first.append(data.hex(" "))
    k32.CloseHandle(ev)
    k32.CloseHandle(h)
    print(f"input reports read in {SECONDS:g} s: {count} ({count / SECONDS:.0f} per second), "
          f"with a non-zero frame: {nonzero}")
    for f in first:
        print(f"  {f}")
    print("frames by register (group parameter): count, CRC right by [U1], values seen")
    for (g, pm), (n, vals, ok) in sorted(tally.items()):
        vs = sorted(vals)
        shown = vs if len(vs) <= 8 else vs[:4] + ["..."] + vs[-4:]
        print(f"  {g:02x} {pm:02x}: {n}, {ok}, {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
