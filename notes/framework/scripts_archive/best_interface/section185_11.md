### 185.11 The user's choices: the highest rate, ASIO drivers slightly above the system's interfaces, shared mode below

The user chose case R1 of 185.5 (185.9, C3): the interface ranked first opens at the highest rate that its input and
its output both accept. The user then added to the rating: "ASIO shall get slightly higher score, shared mode lower".
ASIO drivers are therefore ranked (185.9, C4, case (ii)), and an option that can only run in shared mode ranks below
the others.

Read as the ordered comparison of 185.10, the rating now compares the following, in this order:

1. An interface with an input and an output ranks above one with a single direction.
2. An option that opens in exclusive mode, or through an ASIO driver, ranks above one that can only run in shared
   mode: on Linux the PCM "default", which PipeWire or PulseAudio serves, and on Windows an endpoint that accepts no
   format in exclusive mode.
3. Then the highest rate both directions accept.
4. Then the most bits.
5. Then the most channels.
6. At equal rate, bits and channels, an ASIO driver ranks above the system's interface: the "slightly higher score"
   decides only between options whose specifications tie.
7. Then the system's default, and last the order of the list.

On the devices of Table 424 this gives the following. On Windows the E2x2's ASIO driver ranks first, with 192 kHz in
both directions, above the laptop's own devices at 48 kHz, whose microphone accepts no other rate; it wins there by its
rate, not by rule 6. The engine would then start on that driver, with what that brings (Section 110): one duplex
stream fed by the driver's callback, every channel of the driver, and the driver's buffer sizes. On the Linux test
computer the E2x2 ranks first at 192 kHz, above the codec by its channels, and the PCM "default" ranks last.

With the spectrum's default 8192 points, the main page's band then starts at 187.5 Hz at 192 kHz instead of 46.9 Hz at
48 kHz, and the spectrum's lines are 23.4 Hz apart instead of 5.86 Hz (Eq. 587, Figure 548). A longer transform, set in
the FFT dialog, brings the band's start down again: at 192 kHz a transform of at least 76 800 points keeps it at
20 Hz. No limit is set on the rate, and the spectrum's default length is not scaled with it (cases R2 and R4 are not
taken). A rate given with `--rate` stays the rate (185.6).

Still open: remembering a choice (C5), and Android and a start in shared mode (C6). Nothing is built yet.
