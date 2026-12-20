function sti_compare(dataFolder)
%STI_COMPARE  The indirect STI (from an impulse response) by MATLAB's speechTransmissionIndex (Audio Toolbox R2026a,
%   which states that it follows IEC 60268-16:2020) against the analytic Schroeder value and against the method of
%   the open MATLAB code of Cieslar and Rajmic (github.com/Cieslar-Simon/STI, GPL-3.0; its sti_ir.m and STI_IR.m),
%   re-implemented here from reading that code, not run from it.
%
%   Cases: synthetic exponential decays of white noise with reverberation times of 0.5, 1 and 2 s, the same in every
%   band, and the two impulse responses that repository measured with REW (control_measurements/Position 1 and 2,
%   IR_REW_position_<n>.wav), read from dataFolder/P1 and dataFolder/P2.
%
%   Methods compared, all without background noise:
%     analytic     m(F) = 1/sqrt(1 + (2 pi F T/13.8)^2) at the exact modulation frequencies 10^((-2:11)/10) Hz, the
%                  Schroeder MTF of h^2 ~ exp(-13.8 t/T), then the STI chain without masking (equal MTI in every band).
%     ML pure      speechTransmissionIndex with AddOperationalAuditoryContributions and AddOperationalAmbientNoise off:
%                  the MTF alone (octave filter bank of order 24, filtered backwards, exact modulation frequencies).
%     ML masking   the function's default operational speech levels (IEC 60268-16:2020 Table A.4, 60 dB + [-2.5 0.5
%                  0 -6 -12 -18 -24] dB) with masking and the reception threshold, but AddOperationalAmbientNoise off.
%     ML noise     its default operational noise (NC-35, [52 45 40 36 34 33 32] dB) against those speech levels, with
%                  AddOperationalAuditoryContributions off.
%     ML default   speechTransmissionIndex with its defaults: those speech levels, the NC-35 noise, masking and the
%                  reception threshold.
%     repo         the repository's sti_ir.m as read: octaveFilter(fc, '1/2 octave', FilterOrder 18) run forwards, the
%                  nominal modulation frequencies, each sum over a whole number of modulation periods, no masking
%                  (its default when no levels are given), the same weights.
%     repo 1-oct   the same with '1 octave' filters, to separate the filters' bandwidth from the rest.
%   Usage: sti_compare('<folder holding P1/IR_REW_position_1.wav and P2/IR_REW_position_2.wav>')

fs = 48000;
fmExact = 10.^((-2:11)/10);                     % IEC 60268-16:2020 A.1.4, as in speechTransmissionIndex.m
fmNominal = [0.63 0.8 1 1.25 1.6 2 2.5 3.15 4 5 6.3 8 10 12.5];  % the repository's sti_ir.m
% IEC 60268-16:2020 Table A.1, male weights, as printed in MATLAB's audio.internal.mtf2sti and in sti_ir.m alike
alpha = [0.085 0.127 0.230 0.233 0.309 0.224 0.173];
beta = [0.085 0.078 0.065 0.011 0.047 0.095];

rng(1);
fprintf('%-34s %8s %8s %10s %8s %10s %8s %10s\n', 'Case', 'analytic', 'ML pure', 'ML masking', 'ML noise', ...
    'ML default', 'repo', 'repo 1-oct');
for T = [0.5 1 2]
    n = round(fs*max(3, 5*T));
    t = (0:n-1)'/fs;
    h = randn(n, 1).*exp(-6.9*t/T);             % amplitude decay, so that h^2 ~ exp(-13.8 t/T), 60 dB in T
    mA = 1./sqrt(1 + (2*pi*fmExact*T/13.8).^2);
    stiA = stiFromMtf(repmat(mA(:), 1, 7), alpha, beta);
    report(sprintf('exponential decay, T = %.1f s', T), stiA, h, fs, fmNominal, alpha, beta);
end
for p = 1:2
    f = fullfile(dataFolder, sprintf('P%d', p), sprintf('IR_REW_position_%d.wav', p));
    [h, fsr] = audioread(f);
    report(sprintf('REW impulse response, position %d', p), NaN, h(:, 1), fsr, fmNominal, alpha, beta);
end
end

function report(name, stiA, h, fs, fmNominal, alpha, beta)
stiPure = speechTransmissionIndex(h, fs, AddOperationalAuditoryContributions=false, AddOperationalAmbientNoise=false);
stiMask = speechTransmissionIndex(h, fs, AddOperationalAmbientNoise=false);
stiNoise = speechTransmissionIndex(h, fs, AddOperationalAuditoryContributions=false);
stiDefault = speechTransmissionIndex(h, fs);
stiRepo = stiFromMtf(repoMtf(h, fs, fmNominal, '1/2 octave'), alpha, beta);
stiRepo1 = stiFromMtf(repoMtf(h, fs, fmNominal, '1 octave'), alpha, beta);
fprintf('%-34s %8.3f %8.3f %10.3f %8.3f %10.3f %8.3f %10.3f\n', name, stiA, stiPure, stiMask, stiNoise, ...
    stiDefault, stiRepo, stiRepo1);
end

function mk = repoMtf(h, fs, fm, bw)
% The repository's indirect MTF as read in sti_ir.m: octave filters with the given bandwidth and FilterOrder 18 run
% forwards, then |sum p^2 e^(-j 2 pi F t)|/sum p^2 over the largest whole number of periods of F within the response.
bands = [125 250 500 1000 2000 4000 8000];
len = numel(h);
t = ((1:len) - 1)'/fs;
cycles = floor(len.*fm./fs);
flen = floor(fs.*cycles./fm);
mk = zeros(numel(fm), 7);
for k = 1:7
    of = octaveFilter(bands(k), bw, SampleRate=fs, FilterOrder=18);
    p2 = of(h).^2;
    for j = 1:numel(fm)
        q = p2(1:flen(j));
        tt = t(1:flen(j));
        mk(j, k) = abs(sum(q.*exp(-2i*pi*fm(j)*tt)))/sum(q);
    end
end
end

function sti = stiFromMtf(m, alpha, beta)
% IEC 60268-16:2020 A.2.1: apparent SNR clipped to +-15 dB, TI, MTI per band, weighted sum less the redundancy terms
m = min(m, 1);
snr = 10*log10(m./(1 - m));
snr = max(min(snr, 15), -15);
mti = mean((snr + 15)/30, 1);
sti = sum(alpha.*mti) - sum(beta.*sqrt(mti(1:6).*mti(2:7)));
end
