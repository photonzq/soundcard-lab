"""Prints the installed SciPy's version, the signature of scipy.signal.welch and its noverlap default, and the file
they come from (first run inline). Plan Section 176.8 cites SciPy 1.18.1's defaults for welch and csd, a periodic Hann
window and half a segment's overlap: scipy/signal/_spectral_py.py, lines 515 and 545 (welch) and 690 and 718 (csd).
Run:  python scipy_welch_defaults.py
"""
import inspect

import scipy
import scipy.signal._spectral_py as spectral
from scipy.signal import welch

print(scipy.__version__)
print(inspect.signature(welch))
source = inspect.getsource(welch)
start = source.find("noverlap : int")
print(source[start:start + 260])
print(spectral.__file__)
