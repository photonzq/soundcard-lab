import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''WINDOWS = {  # cosine-sum coefficients, as in scipy.signal.windows and engine/src/spectrum.cpp
    "rect": (1.0,),
    "hann": (0.5, 0.5),
    "blackmanharris": (0.35875, 0.48829, 0.14128, 0.01168),
    "flattop": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),
}
LOBE_HALF_WIDTH = {"rect": 1, "hann": 2, "blackmanharris": 4, "flattop": 5}  # main-lobe half width in bins''',
    '''WINDOWS = {  # cosine-sum coefficients, as in scipy.signal.windows and engine/src/spectrum.cpp
    "rect": (1.0,),
    "hann": (0.5, 0.5),
    "blackmanharris": (0.35875, 0.48829, 0.14128, 0.01168),
    "flattop": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),
    # The 7-term Blackman-Harris window of H.-H. Albrecht (ICASSP 2001), as in engine/src/spectrum.cpp.
    "blackmanharris7": (0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                        0.01081174209837, 0.00077658482522, 0.00001388721735),
}
# Main-lobe half width in bins (a K-term cosine sum has its first zero at K bins).
LOBE_HALF_WIDTH = {"rect": 1, "hann": 2, "blackmanharris": 4, "flattop": 5, "blackmanharris7": 7}


def hop_from_overlap(nfft, overlap):
    """Frames between segment starts: round(nfft (1 - overlap)), at least 1 (welch_hop_from_overlap)."""
    return max(1, int(round(nfft * (1.0 - overlap))))''')
# The scope keeps the raw frames of its latest trace, for the waveform measurements.
rep('''        if self.run_state == "armed":
            self.run_state = "stopped"
        dx = 1.0 / self.rate''', '''        if self.run_state == "armed":
            self.run_state = "stopped"
        self.last_raw = seg  # the raw frames of the trace, for the waveform measurements
        dx = 1.0 / self.rate''')
rep('''        self.history = History(channels, int(rate * 2.2))  # spans up to 1 s with room to find a trigger
        self.last = None
        self.untriggered = 0  # updates without a trigger in auto mode
        self.triggered = False
        self._reset_chain()''', '''        self.history = History(channels, int(rate * 2.2))  # spans up to 1 s with room to find a trigger
        self.last = None
        self.last_raw = None
        self.untriggered = 0  # updates without a trigger in auto mode
        self.triggered = False
        self._reset_chain()''')
# The spectrum takes the overlap, with the engine's hop rule.
rep('''        self.nfft, self.window_kind = 8192, "flattop"
        self.mode, self.length_by, self.count, self.seconds = "linear", "unbounded", 100, 1.0''',
    '''        self.nfft, self.window_kind, self.overlap = 8192, "flattop", 0.5
        self.mode, self.length_by, self.count, self.seconds = "linear", "unbounded", 100, 1.0''')
rep('''    def configure(self, nfft=None, window_kind=None, mode=None, length_by=None, count=None, seconds=None, cross=None,
                  pair=None):
        setup = clear = False''', '''    def configure(self, nfft=None, window_kind=None, mode=None, length_by=None, count=None, seconds=None, cross=None,
                  pair=None, overlap=None):
        setup = clear = False
        if overlap is not None and 0.0 <= float(overlap) <= 0.875 and float(overlap) != self.overlap:
            self.overlap, setup = float(overlap), True''')
rep('''        self.hop = self.nfft // 2
        self.seg = np.zeros((self.nfft, self.channels), dtype=np.float64)''',
    '''        self.hop = hop_from_overlap(self.nfft, self.overlap)
        self.seg = np.zeros((self.nfft, self.channels), dtype=np.float64)''')
rep('''    Segments of nfft samples advance by nfft / 2; at a break the partial segment is dropped and the average goes on.''',
    '''    Segments of nfft samples advance by the hop, round(nfft (1 - overlap)); at a break the partial segment is dropped and
    the average goes on.''')
p.write_text(s, encoding="utf-8")
print("processing.py extended")
