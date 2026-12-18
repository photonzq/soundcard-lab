### 89.9 The pilot's search beyond the buffering is an engine start option, 0.5 s by default

The Linux loop's probe (Section 89.8) found its pilot 0.119 s after the command, inside the search of the streams'
buffering plus 0.5 s, so the widening to 2 s was not what that path needed. The widening costs every alignment time,
since an alignment waits for its whole search, and it gives unrelated noise more lags on which to pass the limit, while
only a path longer than the buffering plus 0.5 s, such as through a wireless or network link, gains from it. The user
chose to make the search an option given when the engine starts, as a number of seconds, with the default back at 0.5 s;
the pages, the gateway and the presets have no control for it.

**The option.** `engine --pilot-search-s S` makes a stepped run and Align delay search for their pilot over the streams'
buffering plus $S$ seconds. Without the option $S = 0.5$, the engine's search as it was before Section 89.8; the impulse
methods keep that search in every case, since it enters their record and impulse result. The engine keeps $S - 0.5$ s in
`FraRun::pilot_search_extra_s`, which is 0 for an $S$ of 0.5 or less, and `fra_pilot_search` (`engine/src/fra_run.h`)
widens the run's search by it, as far as the input ring holds it after the pilot and never below the search itself:

$$
F = \max\Big(F_0,\ \min\big(F_0 + \mathrm{round}\big((S - 0.5)\,f_s\big),\ C - W - P\big)\Big),\tag{354}
$$

where $F$ is the pilot's search in frames, $F_0$ the engine's search in frames (the streams' buffering plus 0.5 s),
$f_s$ the sample rate, $C$ the input ring's capacity in frames, $W$ its largest write in frames and $P$ the pilot's
length in frames. The engine refuses the option at start, with exit code 2 and a line naming it, when its value is not
finite or lies outside 0 to $10^6$ s, the bound that Align time has too, which keeps the frame counts inside 64 bits;
any other value is taken, and one below 0.5 searches the 0.5 s. When $S$ is above 0.5 the engine says so at start, as
"FRA: a pilot searched for over the streams' buffering plus 2 s (--pilot-search-s)" for $S = 2$. The option is given on
the engine's command line, in the environment variable `SCM_ENGINE_ARGS`, or through the launcher as `soundcardlab
--engine-arg --pilot-search-s --engine-arg 2`, and it holds for the engine's life. The Sweeps page aligns with the same
Align delay (Section 89.7), so it follows the option too.

**What $S$ to give.** The pilot is found when the path's delay, counted from the command, lies inside the buffering plus
$S$, so $S$ has to exceed the path's delay less the streams' buffering, with some room. The delay kept, which the page
shows after an Align delay, gives the path's delay once one alignment has found it. The input ring bounds the search
through $C - W - P$ in Eq. (354): with the default ring of 10 s (`--ring-seconds`), which at 48 kHz is rounded up to
$C = 2^{19} = 524288$ frames, 10.9 s, an Align time $T$ leaves room for a search of about $10.9 - T$ s, the buffering
included, and a longer path needs a longer ring as well.

**What it costs.** An alignment waits for its whole window, the pilot and the search, so a run without a delay kept
starts measuring $S - 0.5$ s later than by default, and Align delay takes its Align time plus the buffering plus $S$.
Unrelated noise gets $L = (t_b + S)\,f_s$ lags, $t_b$ being the streams' buffering, and by Eq. (330) the share of
alignments in which it passes $6/\sqrt{N}$ somewhere is

$$
P_\mathrm{fa} \approx 2L\,Q(6) = 2\,(t_b + S)\,f_s\,Q(6),\qquad Q(6) = 9.87 \times 10^{-10}.\tag{355}
$$

With an assumed $t_b = 0.1$ s at 48 kHz, $S = 0.5$ gives $L = 28800$ and
$P_\mathrm{fa} = 2 \times 28800 \times 9.87 \times 10^{-10} = 5.7 \times 10^{-5}$; $S = 2$ gives $L = 100800$ and
$2.0 \times 10^{-4}$; $S = 5$ gives $L = 244800$ and $4.8 \times 10^{-4}$. At 192 kHz each is four times larger:
$2.3 \times 10^{-4}$, $8.0 \times 10^{-4}$ and $1.9 \times 10^{-3}$.

**Checks.** In `engine/diagnostics/dsp_checks.cpp`, `fra_pilot_search` with no extra gives 24000 frames, the search
alone, for the 0.35 s pilot in a ring of $2^{19}$, and with 1.5 s the four values of Section 89.8. Through the check's
loop, a path of 0.75 s is missed by default ("No alignment signal found.") and found with `--pilot-search-s 2`, every
point within $7 \times 10^{-8}$ dB and $4 \times 10^{-9}$°, and a path of 2.1 s is missed with it; all 837 checks pass.
`frontend/checks/options_check.py` sees `--pilot-search-s` of $-1$, nan and $2 \times 10^6$ refused with exit code 2 and
a line naming the option, and 2 and 0.2 taken. The FRA page's tip `fra-align-help` gives the search as the buffering
plus 0.5 s and names the option; the 19 tips of `fra.html` match their sources, and `fra_page_check.js` and
`info_icons_check.js` pass. The Windows build has no warnings. Not tried: the engine on a device with the option, and
the Linux build.
