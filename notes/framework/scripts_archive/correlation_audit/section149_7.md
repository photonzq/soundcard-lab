### 149.7 The averages are complex, as they must be, and what a vector average would be

The user asked whether the correlation's averaging must be complex. It is. For a pair the engine averages the
cross-spectrum $G_{ab}(k)=\overline{X_a(k)}\,X_b(k)$ as a complex number, its real and its imaginary part each with the
record's weight, and only then transforms back (`process_record` in `engine/src/correlation.cpp`); the inverse
transform being linear, this is the same as averaging each record's correlation lag by lag. For an autocorrelation the
product $\lvert X_a(k)\rvert^2$ is real and never negative, and its average is the same average. The record energies
the rows are divided by are averaged with the same weights.

**Why it must be complex.** With $b$ the signal $a$ delayed by $\tau_0$ frames,
$X_b(k)=X_a(k)\,e^{-i2\pi k\tau_0/M}$ and $G_{ab}(k)=\lvert X_a(k)\rvert^2e^{-i2\pi k\tau_0/M}$: every record brings
the same phase at bin $k$, so the records'
products add. A part the two signals do not share brings a phase that changes from record to record, so its products
cancel, and what remains of it falls as $1/\sqrt{K}$ over $K$ independent records (Eq. 531). An average of the
magnitudes $\lvert G_{ab}\rvert$ would keep neither: the part not shared would add up to a floor that does not fall
with $K$, and the phase that carries the delay would be gone, since the inverse transform of a real average that is
never negative is even in the lag and largest at lag 0, whatever $\tau_0$ is.

**What a vector average would be.** In the spectrum's sense a vector average averages the transforms $X_a$ and $X_b$
themselves over records before any product is formed, as the main page's spectrum does with triggered records only
(interfaces.md, Section 31.1; framework_plan.md, Eq. 215). It keeps only what repeats with the same phase in every
record: it serves a periodic stimulus whose period the records are locked to, a periodic noise or a maximum-length
sequence of the record's length with the records started on its period, whose noise in each signal is averaged away
before the product, so that the correlation of the averages is the stimulus's own through the two paths. A random
noise never repeats and averages to zero that way, so the correlation of a random noise cannot use it; the average of
the products, which the page keeps, is the one that holds for any signal. The page offers no synchronous average; it
would be a measurement of its own.
