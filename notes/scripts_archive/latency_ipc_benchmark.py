"""Short benchmark (about 20 s): what Python, inter-process communication and plotting cost in time.

The question behind it: can a program with a native capture engine and a Python front end, or a Python processing
process, have zero dead time and a responsive window, and what latency does each hand-over add? No audio device is
opened. Every result is printed as a distribution (median, 99th and 99.9th percentile, maximum), because dead time and
stutter come from the worst cases, not the typical one.

Tests
  A. Stream worker in Python: per-block processing time for 10 ms blocks of two channels at 192 kHz (lock-in with
     4th-order low-pass and decimation, pole-zero trapezoid, trigger, Welch segment accumulation), 2000 blocks; and
     the pauses of Python's cyclic garbage collector during that run (gc.callbacks).
  B. Full garbage collection with a large object heap (two million small objects, as a big application might hold).
  C. Wake-up latency inside one process: a threading.Event set by one thread and awaited by another; and the actual
     duration of time.sleep(1 ms).
  D. Between two processes: one-way latency of a 10 ms audio block written into shared memory and announced through
     a multiprocessing pipe (block copied out on arrival); round trip of a small message over a pipe, over a localhost
     TCP socket, and over ZeroMQ REQ/REP on localhost TCP (if pyzmq is installed); copy of one second of two-channel
     audio out of shared memory.
  E. Drawing with PyQtGraph on PySide6 (offscreen platform, software raster): set the data and paint an 800 x 400
     plot of two 4096-point spectra, an 8192-channel histogram (filled and unfilled), and one second of a 192 kHz trace with
     downsampling; run in a separate process.

On Windows time.perf_counter_ns() reads the performance counter (QPC), which is common to all processes, so one-way
latencies between processes can be taken from it.
"""
import gc
import os
import platform
import socket
import statistics
import sys
import threading
import time
from multiprocessing import Pipe, Process, Queue
from multiprocessing import shared_memory

import numpy as np
import scipy.signal as sig

FS = 192_000
BLOCK = FS // 100            # 10 ms
NCH = 2


def dist(name, values_s, unit="ms"):
    v = np.asarray(values_s, dtype=float)
    k = 1e3 if unit == "ms" else 1e6
    q = np.percentile(v, [50, 99, 99.9]) * k
    print(f"{name:<66s} median {q[0]:8.3f}  p99 {q[1]:8.3f}  p99.9 {q[2]:8.3f}  max {v.max() * k:8.3f} {unit}"
          f"  (n = {len(v)})")


# ---------------------------------------------------------------- A. stream worker
def stream_worker_test(nblocks=2000):
    rng = np.random.default_rng(2)
    data = rng.standard_normal((NCH, BLOCK * 50))          # 0.5 s of noise, reused cyclically
    sos = sig.butter(4, 100, fs=FS, output="sos")
    zi_lock = np.zeros((sos.shape[0], NCH, 2), dtype=complex)
    dk = np.zeros(5); dk[0], dk[4] = 1, -1
    dl = np.zeros(6); dl[0], dl[5] = 1, -1
    b = np.convolve(np.convolve(dk, dl), [10.6, -9.6])
    a = np.convolve([1, -1], [1, -1])
    zi_trap = np.zeros((NCH, max(len(a), len(b)) - 1))
    nseg = 16384
    win = sig.windows.hann(nseg)
    seg_buf = np.zeros((NCH, 0))
    psd_acc = np.zeros((NCH, nseg // 2 + 1))
    phase = 0.0
    w = 2 * np.pi * 1234.5 / FS
    t = np.arange(BLOCK)
    gc_pauses = []
    gc_start = [0.0]

    def cb(phase_name, info):
        if phase_name == "start":
            gc_start[0] = time.perf_counter()
        else:
            gc_pauses.append(time.perf_counter() - gc_start[0])

    gc.callbacks.append(cb)
    times = []
    try:
        for i in range(nblocks):
            j = (i % 50) * BLOCK
            x = data[:, j:j + BLOCK]
            t0 = time.perf_counter()
            ref = np.exp(-1j * (phase + w * t))
            phase = (phase + w * BLOCK) % (2 * np.pi)
            y, zi_lock = sig.sosfilt(sos, x * ref, axis=-1, zi=zi_lock)
            _ = y[:, ::192]
            s, zi_trap = sig.lfilter(b, a, x, axis=-1, zi=zi_trap)
            above = s > 40.0
            _ = np.flatnonzero(above[:, 1:] & ~above[:, :-1])
            seg_buf = np.concatenate([seg_buf, x], axis=1)
            while seg_buf.shape[1] >= nseg:
                seg = seg_buf[:, :nseg]
                psd_acc += np.abs(np.fft.rfft(seg * win, axis=-1)) ** 2
                seg_buf = seg_buf[:, nseg // 2:]
            times.append(time.perf_counter() - t0)
    finally:
        gc.callbacks.remove(cb)
    print("A. Stream worker in Python, 10 ms blocks, 2 channels at 192 kHz")
    dist("   per-block processing time (block period 10 ms)", times)
    if gc_pauses:
        dist("   cyclic garbage-collector pauses during the run", gc_pauses)
    else:
        print("   no garbage-collector pass ran during the stream test")
    print(f"   load: {100 * sum(times) / (nblocks * BLOCK / FS):.2f} % of one core")


# ---------------------------------------------------------------- B. full GC with a large heap
def big_heap_gc_test():
    heap = [{"i": i, "v": [i]} for i in range(1_000_000)]   # 2 million container objects
    t = []
    for _ in range(3):
        t0 = time.perf_counter()
        gc.collect()
        t.append(time.perf_counter() - t0)
    print("B. Full garbage collection with about two million container objects alive")
    dist("   gc.collect()", t)
    del heap
    gc.collect()


# ---------------------------------------------------------------- C. wake-up in one process
def wake_test(n=2000):
    ev, done = threading.Event(), threading.Event()
    stamps = []
    lat = []

    def waiter():
        for _ in range(n):
            ev.wait()
            lat.append(time.perf_counter() - stamps[-1])
            ev.clear()
            done.set()

    th = threading.Thread(target=waiter)
    th.start()
    for _ in range(n):
        done.clear()
        stamps.append(time.perf_counter())
        ev.set()
        done.wait()
    th.join()
    print("C. Wake-up inside one process")
    dist("   threading.Event set -> waiting thread runs", lat)
    sl = []
    for _ in range(300):
        t0 = time.perf_counter()
        time.sleep(0.001)
        sl.append(time.perf_counter() - t0)
    dist("   actual duration of time.sleep(1 ms)", sl)


# ---------------------------------------------------------------- D. between processes
SLOTS = 64
SLOT_BYTES = NCH * BLOCK * 4


def shm_consumer(shm_name, conn, out_q, n):
    shm = shared_memory.SharedMemory(name=shm_name)
    ring = np.ndarray((SLOTS, NCH, BLOCK), dtype=np.int32, buffer=shm.buf)
    lat = []
    overwritten = 0
    conn.send("ready")                      # the producer starts only after this
    for _ in range(n):
        seq, t_send = conn.recv()
        block = ring[seq % SLOTS].copy()
        lat.append((time.perf_counter_ns() - t_send) * 1e-9)
        overwritten += int(block[0, 0] != seq)
    out_q.put((lat, overwritten))
    del ring
    shm.close()


def pipe_echo(conn, n):
    for _ in range(n):
        conn.send_bytes(conn.recv_bytes())


def tcp_echo(port_q, n):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port_q.put(srv.getsockname()[1])
    c, _ = srv.accept()
    c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    for _ in range(n):
        c.sendall(c.recv(64))
    c.close()
    srv.close()


def zmq_echo(port_q, n):
    import zmq
    ctx = zmq.Context()
    s = ctx.socket(zmq.REP)
    port = s.bind_to_random_port("tcp://127.0.0.1")
    port_q.put(port)
    for _ in range(n):
        s.send(s.recv())
    s.close()
    ctx.term()


def ipc_tests(n=2000):
    print("D. Between two processes")
    shm = shared_memory.SharedMemory(create=True, size=SLOTS * SLOT_BYTES)
    ring = np.ndarray((SLOTS, NCH, BLOCK), dtype=np.int32, buffer=shm.buf)
    a, b = Pipe()
    q = Queue()
    p = Process(target=shm_consumer, args=(shm.name, b, q, n))
    p.start()
    assert a.recv() == "ready"
    next_t = time.perf_counter()
    for seq in range(n):
        next_t += 0.001
        while time.perf_counter() < next_t:
            pass
        ring[seq % SLOTS, :, :] = seq
        a.send((seq, time.perf_counter_ns()))
    lat, overwritten = q.get(timeout=60)
    p.join()
    dist("   10 ms block via shared memory + pipe notice, one way incl. copy", lat)
    print(f"   blocks overwritten before they were read: {overwritten} of {n} (ring of {SLOTS} slots,"
          f" blocks sent every 1 ms, ten times the real rate)")
    one_s = np.zeros((NCH, FS), dtype=np.int32)
    big = shared_memory.SharedMemory(create=True, size=one_s.nbytes)
    src = np.ndarray(one_s.shape, dtype=np.int32, buffer=big.buf)
    src[:] = 7
    t = []
    for _ in range(20):
        t0 = time.perf_counter()
        _ = src.copy()
        t.append(time.perf_counter() - t0)
    dist("   copy 1 s of 2-channel 32-bit audio (1.5 MB) out of shared memory", t)
    del src, ring
    big.close(); big.unlink()
    shm.close(); shm.unlink()

    a, b = Pipe()
    p = Process(target=pipe_echo, args=(b, n))
    p.start()
    msg = b"x" * 64
    a.send_bytes(msg); a.recv_bytes()
    rtt = []
    for _ in range(n - 1):
        t0 = time.perf_counter()
        a.send_bytes(msg)
        a.recv_bytes()
        rtt.append(time.perf_counter() - t0)
    p.join()
    dist("   round trip, 64-byte message, multiprocessing pipe", rtt)

    pq = Queue()
    p = Process(target=tcp_echo, args=(pq, n))
    p.start()
    port = pq.get()
    c = socket.create_connection(("127.0.0.1", port))
    c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    rtt = []
    for _ in range(n):
        t0 = time.perf_counter()
        c.sendall(msg)
        got = 0
        while got < len(msg):
            got += len(c.recv(64))
        rtt.append(time.perf_counter() - t0)
    c.close()
    p.join()
    dist("   round trip, 64-byte message, localhost TCP (no Nagle delay)", rtt)

    try:
        import zmq
        pq = Queue()
        p = Process(target=zmq_echo, args=(pq, n))
        p.start()
        port = pq.get()
        ctx = zmq.Context()
        s = ctx.socket(zmq.REQ)
        s.connect(f"tcp://127.0.0.1:{port}")
        rtt = []
        for _ in range(n):
            t0 = time.perf_counter()
            s.send(msg)
            s.recv()
            rtt.append(time.perf_counter() - t0)
        s.close(); ctx.term()
        p.join()
        dist(f"   round trip, 64-byte message, ZeroMQ {zmq.zmq_version()} REQ/REP over localhost TCP", rtt)
    except ImportError:
        print("   pyzmq not installed")


# ---------------------------------------------------------------- E. drawing
def draw_test(out_q):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6 import QtWidgets
    import pyqtgraph as pg
    app = QtWidgets.QApplication([])
    res = {}
    rng = np.random.default_rng(3)

    def timed(name, widget, update, n=60):
        widget.resize(800, 400)
        widget.show()
        app.processEvents()
        t = []
        for i in range(n):
            t0 = time.perf_counter()
            update(i)
            widget.grab()          # forces a full paint into a pixmap
            t.append(time.perf_counter() - t0)
        res[name] = t

    w1 = pg.PlotWidget()
    c1 = w1.plot(pen="b"); c2 = w1.plot(pen="r")
    f = np.linspace(0, 96e3, 4096)
    spectra = rng.standard_normal((60, 2, 4096))
    timed("two 4096-point spectra", w1, lambda i: (c1.setData(f, spectra[i, 0]), c2.setData(f, spectra[i, 1])))
    w2 = pg.PlotWidget()
    h = w2.plot(stepMode="center", fillLevel=0, brush=(50, 80, 160, 120))
    edges = np.arange(8193)
    hists = rng.poisson(50, (60, 8192)).astype(float)
    timed("8192-channel histogram, filled steps", w2, lambda i: h.setData(edges, hists[i]))
    w2b = pg.PlotWidget()
    h2 = w2b.plot(stepMode="center", pen="b")
    timed("8192-channel histogram, steps without fill", w2b, lambda i: h2.setData(edges, hists[i]))
    w3 = pg.PlotWidget()
    tr = w3.plot(pen="k")
    tr.setDownsampling(auto=True, method="peak")
    tr.setClipToView(True)
    tx = np.arange(FS) / FS
    traces = rng.standard_normal((4, FS))
    timed("one second of a 192 kHz trace, peak downsampling", w3, lambda i: tr.setData(tx, traces[i % 4]), n=30)
    out_q.put(res)


def draw_tests():
    q = Queue()
    p = Process(target=draw_test, args=(q,))
    p.start()
    res = q.get(timeout=120)
    p.join()
    print("E. PyQtGraph on PySide6, offscreen software raster, 800 x 400 pixels: set data and paint")
    for k, v in res.items():
        dist(f"   {k}", v)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    import pyqtgraph
    import PySide6
    print("Python", platform.python_version(), "| numpy", np.__version__, "| PySide6", PySide6.__version__,
          "| pyqtgraph", pyqtgraph.__version__, "| CPU:", platform.processor())
    print()
    stream_worker_test()
    big_heap_gc_test()
    wake_test()
    ipc_tests()
    draw_tests()
