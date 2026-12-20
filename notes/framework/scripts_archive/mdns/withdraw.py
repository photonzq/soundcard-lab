"""Plan Section 112.7: withdraws a DNS-SD instance left registered in Windows's DNS Client, by its full name, host,
port and the gateway's TXT entries (DnsServiceConstructInstance and DnsServiceDeRegister through ctypes). The first
build's deregistration under the name asked for left a renamed instance (NAME(1)) answering; this withdrew it, after a
try without the port and the TXT entries was refused with error 87.

    python withdraw.py "NAME(1)._http._tcp.local" HOST.local PORT"""
import ctypes
import sys
import time
from ctypes import wintypes

dnsapi = ctypes.WinDLL("dnsapi")


class INSTANCE(ctypes.Structure):
    _fields_ = [("pszInstanceName", wintypes.LPWSTR), ("pszHostName", wintypes.LPWSTR),
                ("ip4Address", ctypes.c_void_p), ("ip6Address", ctypes.c_void_p), ("wPort", wintypes.WORD),
                ("wPriority", wintypes.WORD), ("wWeight", wintypes.WORD), ("dwPropertyCount", wintypes.DWORD),
                ("keys", ctypes.c_void_p), ("values", ctypes.c_void_p), ("dwInterfaceIndex", wintypes.DWORD)]


CALLBACK = ctypes.WINFUNCTYPE(None, wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(INSTANCE))


class REQUEST(ctypes.Structure):
    _fields_ = [("Version", wintypes.ULONG), ("InterfaceIndex", wintypes.ULONG),
                ("pServiceInstance", ctypes.POINTER(INSTANCE)), ("pRegisterCompletionCallback", CALLBACK),
                ("pQueryContext", ctypes.c_void_p), ("hCredentials", wintypes.HANDLE), ("unicastEnabled", wintypes.BOOL)]


dnsapi.DnsServiceConstructInstance.restype = ctypes.POINTER(INSTANCE)
dnsapi.DnsServiceConstructInstance.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p,
                                               wintypes.WORD, wintypes.WORD, wintypes.WORD, wintypes.DWORD,
                                               ctypes.c_void_p, ctypes.c_void_p]
dnsapi.DnsServiceDeRegister.argtypes = [ctypes.POINTER(REQUEST), ctypes.c_void_p]
dnsapi.DnsServiceDeRegister.restype = wintypes.DWORD

done = []


@CALLBACK
def on_done(status, ctx, inst):
    done.append(status)


full, host, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
KEYS = (wintypes.LPCWSTR * 2)("txtvers", "path")
VALS = (wintypes.LPCWSTR * 2)("1", "/")
inst = dnsapi.DnsServiceConstructInstance(full, host, None, None, port, 0, 0, 2, ctypes.cast(KEYS, ctypes.c_void_p), ctypes.cast(VALS, ctypes.c_void_p))
req = REQUEST(1, 0, inst, on_done, None, None, False)
rc = dnsapi.DnsServiceDeRegister(ctypes.byref(req), None)
print("DnsServiceDeRegister returned", rc)
for _ in range(50):
    if done:
        break
    time.sleep(0.1)
print("callback status", done)
