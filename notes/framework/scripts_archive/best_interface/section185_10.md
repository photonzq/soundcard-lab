### 185.10 The user's direction: a basic rating from what the start already knows, and the options ranked by it

The user's words: "we just need a basic rating for each interface from the instantly available parameters and rank
the options". This narrows the section as follows.

- Nothing is measured or timed, for any input or output. The probe that every start already runs is a question to
  the driver (`IsFormatSupported` on Windows, the tests of the hardware parameters on Linux): it asks which rates,
  channel counts and formats an endpoint accepts, and it plays and records nothing. Figure 548 is not a measurement
  either. It evaluates the rule by which the main page's band starts (Eq. 587), to show what the highest rate does to
  the default spectrum.
- The rating uses only what that probe already finds. The rates are kept today. The formats and the channel counts
  it finds among those it tries are kept in the record instead of being dropped (185.8, item 1), which asks the
  driver nothing more. Probing further channels (185.8, item 2) is dropped.
- The rating of an interface, its endpoints grouped as in 185.3, is the rules of 185.4 compared in their order: both
  directions, the highest rate both accept, the most bits, the most channels, and the system's default.
- The options are ranked by it: the Settings dialog's device lists put the best interface's endpoints first. The
  engine opens the best interface at start when nothing names a device (185.6).

This is way (b) or (c) of 185.7 with the probe's existing answers only; which of the two depends on the rate (185.9,
C3). Still open: the rate (C3), ASIO drivers in the ranking (C4), remembering a choice (C5), and Android and shared
mode (C6).
