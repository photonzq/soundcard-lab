### 172.5 The user's choices: the page measures, the mean and the median, the main page's plots, a 5th percentile

The user chose M1, T1 with T3, W1 and B2 of Table 398. The page measures the background from the frames or rows that
arrive over the set length. The gear offers the mean and the median. The subtraction applies to the main page's
spectrum and spectrogram as drawn, with their cursors, octave bands, band power and pictures, while Save CSV, the
Measurements panel and the 3D and zoom windows keep the raw levels. Bottom goes to the level below which 5 % of the
background's bins over the frequencies shown lie.

The median leaves one question, since a bin of noise and a bin with a steady line call for different corrections. One
segment's power in a bin of Gaussian noise is its mean times $\chi^2_2/2$, an exponential distribution, whose median is
$\ln 2 = 0.693$ of the mean, $-1.59$ dB. A frame averaged over $K_f$ equivalent segments is close to
$\chi^2_{2K_f}/(2K_f)$ times the mean, whose median is 0.839 of it for $K_f = 2$ ($-0.76$ dB), 0.918 for 4 ($-0.37$ dB)
and 0.970 for 11 ($-0.13$ dB), computed with `scipy.stats.chi2.median`; the approximation $(1 - 1/(9K_f))^3$ of E. B.
Wilson and M. M. Hilferty ("The distribution of chi-square", Proc. Natl. Acad. Sci. USA 17(12), 684-688 (1931),
https://doi.org/10.1073/pnas.17.12.684) is within 0.4 % of these from $K_f = 2$ on, and 1.3 % high at $K_f = 1$, where
$\ln 2$ is exact. The power of a steady line well above the noise hardly scatters, so its median is its mean. The
spectrogram's rows are single segments, $K_f = 1$; the spectrum's frames have the equivalent count that the page
receives with them (`equivalent_segments`), 1 at the default, the latest segment.

- *C1, no correction.* Steady lines are removed exactly. A noise floor measured from single segments is taken 1.59 dB
  low, so that $1 - \ln 2 = 0.31$ of its power, $10\log_{10}0.31 = -5.1$ dB, remains after the subtraction on average;
  from frames averaged over 11 segments, $1 - 0.970 = 0.030$, $-15.2$ dB.
- *C2, the noise's correction.* The median is divided by the median-to-mean ratio of the frames' own count, $\ln 2$ for
  single segments: noise is removed on average, as by the mean. A steady line is then taken as up to $1/\ln 2 = 1.44$
  times its power, so its bin goes to the floor, and a signal at that frequency loses up to 0.44 of the line's power.
- *C3, a correction for each bin.* The frames' scatter in a bin tells noise, which scatters by its mean over
  $\sqrt{K_f}$, from a steady line, which hardly scatters, and the bin gets the correction of the one it resembles:
  right for both, but the scatter is itself estimated from the few frames of the measurement, 11 in 1 s for the
  default spectrum, and a bin of a line in noise gets a correction between the two.
