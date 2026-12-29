"""How much the mean of H_r / H = 1 / (1 + z), z complex Gaussian of variance 1 / S, scatters over 4000 trials, for
S = 2, 3 and 4: the standard deviation of the mean over 400 repetitions and its 99.5th percentile, beside the expected
1 - e^(-S) (plan Eq. 574). It set the tolerance of the engine's check of H_r's bias with noise on the reference
(engine/diagnostics/fra_snr_checks.cpp, check_stepped_ratio): at S = 2 the mean of 4000 trials scatters by about 0.0215,
so 16000 trials scatter by about 0.011 and the tolerance 0.05 is about 4.5 of those. First run from a scratch folder.
Run:  python hr_tolerance_sim.py
"""
import numpy as np

rng = np.random.default_rng(5)
for S in (2.0, 3.0, 4.0):
    means = []
    for rep in range(400):
        z = (rng.standard_normal(4000) + 1j * rng.standard_normal(4000)) * np.sqrt(0.5 / S)
        means.append(np.mean(1 / (1 + z)).real)
    means = np.array(means)
    print(f"S={S}: expected {1 - np.exp(-S):.4f}, mean of means {means.mean():.4f}, "
          f"sd of the mean {means.std():.4f}, 99.5th pct |dev| {np.quantile(np.abs(means - (1 - np.exp(-S))), 0.995):.4f}")
