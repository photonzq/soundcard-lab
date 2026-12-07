"""Short benchmark (about 15 s): the Python side of spectrograms and colour-graded displays.

Colour-graded (persistence, density) displays and spectrograms are images that grow from every trace or every FFT.
This script times the work that stays in Python or native code whatever draws the image, and the drawing of the same
images with PyQtGraph for comparison. No browser is involved.

  A. Spectrogram rows: 8192-point FFT of a Hann-windowed segment, conversion to dB and quantisation to 8 bits.
  B. Density accumulation: one second of a 192 kHz signal binned into a 1600 x 512 (column x level) map with
     numpy.bincount, as a colour-graded scope display that uses every sample; the same for 93.75 spectra per second
     of 4097 bins into a 4097 x 512 map (a spectrum density display); and one persistence decay step of the map.
  C. Colour mapping on the CPU: an 8-bit image through a 256-entry RGBA lookup table, for 1024 x 512 and
     2048 x 1024 pixels.
  D. Compression of an 8-bit log-scaled density snapshot (1024 x 512) and of a spectrogram row with zlib.
  E. PyQtGraph ImageItem on PySide6, offscreen software raster, 800 x 400 pixels: set an image with a fixed colour map
     and levels and paint it, for a 1024 x 4096 spectrogram (8-bit and 32-bit float) and a 512 x 1600 density map.
"""
import os
import platform
import sys
import time
import zlib
from multiprocessing import Process, Queue

import numpy as np

FS = 192_000


def stats(name, t, extra=""):
    v = np.asarray(t) * 1e3
    print(f"   {name:<62s} median {np.median(v):8.3f}  max {v.max():8.3f} ms{extra}")


def timed(fn, n):
    t = []
    for _ in range(n):
        t0 = time.perf_counter()
        out = fn()
        t.append(time.perf_counter() - t0)
    return t, out


def part_a():
    print("A. Spectrogram rows (8192-point FFT, Hann, dB, 8-bit)")
    rng = np.random.default_rng(6)
    x = rng.standard_normal(8192).astype(np.float32)
    w = np.hanning(8192).astype(np.float32)
    lo, hi = -140.0, 0.0

    def row():
        s = np.fft.rfft(x * w)
        db = 10 * np.log10(np.abs(s) ** 2 + 1e-30)
        return np.clip((db - lo) * (255 / (hi - lo)), 0, 255).astype(np.uint8)

    t, r = timed(row, 300)
    stats(f"one row of {r.size} bins", t, f"; at 93.75 rows/s (75 % overlap) "
                                          f"{100 * np.median(t) * 93.75:.2f} % of one core")


def part_b():
    print("B. Density accumulation with every sample or every spectrum")
    rng = np.random.default_rng(7)
    sig = np.sin(2 * np.pi * 1000 * np.arange(FS) / FS) + 0.1 * rng.standard_normal(FS)
    ncol, nlev = 1600, 512
    col = (np.arange(FS) % 1920) * ncol // 1920            # 10 ms per screen width, 1920 samples per sweep
    dmap = np.zeros(ncol * nlev, dtype=np.uint32)

    def scope():
        lev = np.clip(((sig + 1.5) / 3.0 * nlev).astype(np.int64), 0, nlev - 1)
        dmap[:] += np.bincount(col * nlev + lev, minlength=ncol * nlev).astype(np.uint32)

    t, _ = timed(scope, 20)
    stats("scope map 1600 x 512, one second of samples (192 000 points)", t,
          f"; {100 * np.median(t):.2f} % of one core")
    nb, nspec = 4097, 94
    spectra = rng.standard_normal((nspec, nb)).astype(np.float32) * 10 - 80
    bins = np.tile(np.arange(nb), nspec)
    smap = np.zeros(nb * nlev, dtype=np.uint32)

    def spec_density():
        lev = np.clip(((spectra.ravel() + 140) / 140 * nlev).astype(np.int64), 0, nlev - 1)
        smap[:] += np.bincount(bins * nlev + lev, minlength=nb * nlev).astype(np.uint32)

    t, _ = timed(spec_density, 20)
    stats("spectrum density 4097 x 512, one second of spectra (94 x 4097 points)", t,
          f"; {100 * np.median(t):.2f} % of one core")
    pers = rng.random((nlev, ncol)).astype(np.float32)

    def decay():
        np.multiply(pers, np.float32(0.95), out=pers)

    t, _ = timed(decay, 100)
    stats("persistence decay of the 1600 x 512 map, one frame", t,
          f"; at 30 frames/s {100 * np.median(t) * 30:.2f} % of one core")


def part_c():
    print("C. Colour mapping on the CPU (8-bit image through a 256-entry RGBA table)")
    lut = (np.random.default_rng(8).random((256, 4)) * 255).astype(np.uint8)
    for h, w in ((512, 1024), (1024, 2048)):
        img = np.random.default_rng(9).integers(0, 256, (h, w), dtype=np.uint8)
        t, _ = timed(lambda: lut[img], 30)
        stats(f"{w} x {h} pixels", t)


def part_d():
    print("D. Compression with zlib (8-bit log-scaled snapshot)")
    rng = np.random.default_rng(10)
    yy = np.arange(512)[:, None]
    xx = np.arange(1024)[None, :]
    band = np.exp(-((yy - 256 - 100 * np.sin(2 * np.pi * xx / 1024)) / 20) ** 2)
    snap = np.clip(np.log1p(band * 1e4 + rng.poisson(0.2, band.shape)) / np.log1p(1e4) * 255, 0, 255).astype(np.uint8)
    raw = snap.tobytes()
    for level in (1, 6):
        t, comp = timed(lambda: zlib.compress(raw, level), 20)
        stats(f"density snapshot 1024 x 512 (512 kB), level {level}", t, f"; {len(comp) / 1024:.1f} kB")
    row = np.clip(rng.normal(60, 15, 4097), 0, 255).astype(np.uint8).tobytes()
    t, comp = timed(lambda: zlib.compress(row, 1), 200)
    stats("spectrogram row of 4097 noisy 8-bit bins, level 1", t, f"; {len(comp) / 1024:.2f} of 4.00 kB")


def draw_worker(q):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6 import QtWidgets
    import pyqtgraph as pg
    app = QtWidgets.QApplication([])
    rng = np.random.default_rng(11)
    cmap = pg.colormap.get("viridis")
    res = {}
    cases = {
        "spectrogram 1024 x 4096, 8-bit": (rng.integers(0, 256, (4, 1024, 4096), dtype=np.uint8), (0, 255)),
        "spectrogram 1024 x 4096, 32-bit float": (rng.random((4, 1024, 4096), dtype=np.float32), (0, 1)),
        "density map 512 x 1600, 32-bit float": (rng.random((4, 512, 1600), dtype=np.float32), (0, 1)),
    }
    for name, (frames, levels) in cases.items():
        for ds in (False, True):
            w = pg.PlotWidget()
            img = pg.ImageItem(axisOrder="row-major")
            img.setColorMap(cmap)
            img.setAutoDownsample(ds)
            w.addItem(img)
            w.resize(800, 400)
            w.show()
            img.setImage(frames[0], levels=levels, autoLevels=False)
            app.processEvents()
            t = []
            for i in range(20):
                t0 = time.perf_counter()
                img.setImage(frames[i % 4], levels=levels, autoLevels=False)
                w.grab()
                t.append(time.perf_counter() - t0)
            res[f"{name}, {'auto-downsampled' if ds else 'full resolution'}"] = t
    q.put(res)


def part_e():
    print("E. PyQtGraph ImageItem on PySide6, offscreen software raster, 800 x 400: set image and paint")
    q = Queue()
    p = Process(target=draw_worker, args=(q,))
    p.start()
    res = q.get(timeout=180)
    p.join()
    for k, v in res.items():
        stats(k, v)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    import pyqtgraph
    import PySide6
    print("Python", platform.python_version(), "| numpy", np.__version__, "| PySide6", PySide6.__version__,
          "| pyqtgraph", pyqtgraph.__version__, "| CPU:", platform.processor())
    part_a()
    part_b()
    part_c()
    part_d()
    part_e()
