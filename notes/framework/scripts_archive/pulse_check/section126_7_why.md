The folded lines cannot be left to the output's filter. A sampled signal holds nothing above $f_s/2$, so the samples
of a waveform with harmonics above it describe another signal below it. The converter rebuilds that signal, the one
band-limited signal through the samples, and its reconstruction filter removes the images above $f_s/2$ but not lines
that already lie below. Band-limiting the waveform before its samples are taken is the generator's counterpart of an
analog-to-digital converter's anti-aliasing filter, which does the same to an analog square before sampling it,
Gibbs' overshoot included. What the folded lines do depends on the period. When the period is not a whole number of
frames, they fall between the harmonics: the 50 % square at 997 Hz carries lines from $-28$ dB down, which a spectrum,
a THD+N or an intermodulation measurement of the device under test takes as the device's own. Its edges also wander
from period to period: the samples switch at the first frame after each edge, so the rebuilt edge lies midway between
that frame and the one before, up to half a frame, $0.5/48\,000 = 10.4\ \mu$s, from its true time. When the period is a
whole number of frames, $f = f_s/N$, the samples repeat every $N$ frames, every folded harmonic lands on a harmonic,
and no line falls between them. Instead each harmonic below $f_s/2$ carries all the harmonics that fold onto it. For a
50 % square of level $A$, $N/2$ frames high and $N/2$ low, the discrete Fourier transform of one period gives the odd
harmonic $k$ the sum $X_k = A\, (1 - e^{-j\pi k})^2 / (1 - e^{-j 2\pi k/N}) = 4A / (1 - e^{-j 2\pi k/N})$, of
magnitude $2A / \sin(\pi k/N)$, so the amplitude $2|X_k|/N = (4A/N) / \sin(\pi k/N)$ against the square's $4A/(\pi k)$,
a ratio $(\pi k/N) / \sin(\pi k/N)$. At $N = 48$, 1000 Hz at 48 kHz, it is 1.0007 ($+0.006$ dB) for the fundamental,
1.092 ($+0.76$ dB) at 11 kHz and 1.509 ($+3.57$ dB) at 23 kHz (`scripts_archive/pulse_check/naive_commensurate.py`,
which an FFT of the samples confirms). Either way the naive stimulus is not the square it claims to be: lines between
the harmonics or wrong harmonic levels, edges off their times, and no pulse narrower than a frame. The band-limited
square is the square with nothing above the band, which is all a sampled output can carry.
