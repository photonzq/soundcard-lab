"""Named shared-memory mappings of the engine, opened read-write by name, with NumPy views and raw addresses for the
atomic operations of atomics.py. On Windows a mapping is a named file mapping (Local\\scm-...); on Linux a POSIX
shared-memory object in /dev/shm (/scm-<uid>-..., interfaces.md, Section 27.1), which a client never removes."""
import ctypes
import os
from multiprocessing import shared_memory

import numpy as np


class _SharedMemory(shared_memory.SharedMemory):
    """SharedMemory whose clean-up at garbage collection stays quiet while NumPy views still point into the mapping:
    the mapping is then released with the last view, or when the process ends."""

    def __del__(self):
        try:
            self.close()
        except BufferError:
            pass


class Mapping:
    def __init__(self, name):
        self.name = name
        # create=False attaches to an existing mapping and fails if there is none; track=False keeps Python's
        # resource tracker away from a mapping that belongs to the engine.
        # On POSIX, SharedMemory adds the leading slash itself.
        local = name if os.name == "nt" else name.lstrip("/")
        try:
            self._shm = _SharedMemory(name=local, create=False, track=False)
        except TypeError:  # Python before 3.13 has no track argument and registers every attached mapping
            self._shm = _SharedMemory(name=local, create=False)
            if os.name != "nt":  # with the resource tracker, which would remove the engine's object at exit
                from multiprocessing import resource_tracker
                resource_tracker.unregister(self._shm._name, "shared_memory")
        self.buf = self._shm.buf
        self.size = self._shm.size
        self._anchor = ctypes.c_char.from_buffer(self.buf)
        self.base = ctypes.addressof(self._anchor)

    def view(self, dtype, offset, count=1):
        return np.frombuffer(self.buf, dtype=dtype, count=count, offset=offset)

    def copy(self, offset, nbytes):
        return bytes(self.buf[offset:offset + nbytes])

    def address(self, offset):
        return self.base + offset

    def close(self):
        # Views into the buffer keep it exported; the mapping is released when the last view is gone.
        self._anchor = None
        self.buf = None
        try:
            self._shm.close()
        except BufferError:
            pass
