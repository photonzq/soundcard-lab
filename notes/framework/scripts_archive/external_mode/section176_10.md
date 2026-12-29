### 176.10 The user's choices on a long free run

On 2026-12-29 the user chose, on 176.9's questions, the continuous reader (Figure 514): a `StreamReader` in the FRA's
own thread whose pieces feed the cross-spectrum, a piece after a break starting a new segment, and overloaded segments
left out and counted. The table travels in a results slot of its own (Figure 517): the whole band in one buffer per
update, the slot's kind marking the external run, so that `FraResultInfo` gains no field. The longest segment a free
run takes is $2^{18}$ points, 5.461 s and 0.18 Hz at 48 kHz, which sizes the slot at 6.82 MB: 13 rows of floats for
each of the 131 073 bins up to the Nyquist frequency. A Minimum dwell whose segment would be longer is refused, as the
stepped sine refuses a dwell too long for its buffers today ("Dwell too long for the buffers."). Nothing is built yet;
with 176.8 and the acceptance recorded in 176.9, these choices complete the design that the build of 176.6 follows.
