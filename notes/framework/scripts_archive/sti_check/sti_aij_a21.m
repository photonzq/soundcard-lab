function sti_aij_a21(fbFile)
%STI_AIJ_A21  MATLAB's speechTransmissionIndex (Audio Toolbox R2026a) on benchmark problem A-21 of the Architectural
%   Institute of Japan (https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html): an impulse response of white
%   noise decaying with a reverberation time of about 3 s, a speech level with the noise included, a background noise
%   level, and the STI computed to IEC 60268-16:2020 by three contributors (Hoshi 0.311, Okubo 0.311, Nishikawa
%   0.310). Compares the MTF at 0.63 and 12.5 Hz (the page's Step 3), the MTI per band (Step 17) and the STI (Step
%   18), and the same with the masking taken from the speech intensity alone instead of speech and noise.
%   Usage: sti_aij_a21('<path of a21.fb>')   (288000 little-endian float32 samples at 48 kHz, from that page)

fs = 48000;
fid = fopen(fbFile, 'r', 'ieee-le');
h = fread(fid, inf, 'float32');
fclose(fid);

% The page's "Results of level measurement" table: L_k with the noise included, and L_N,k (dB)
Lk = [50 45 42 40 36 36 30];
LN = [48 40 34 30 27 25 23];
LS = 10*log10(10.^(Lk/10) - 10.^(LN/10));      % Step 4: the speech level alone

% Published values from the page: Step 3 (MTF rows at 0.63 and 12.5 Hz), Step 17 (MTI_k), Step 18 (STI)
pubM063 = [0.74027 0.76969 0.73996 0.75997 0.75384 0.75173 0.75363];
pubM125 = [0.10909 0.02897 0.12429 0.04061 0.05796 0.03333 0.03464];
pubMTI = [0.13099 0.28440 0.33010 0.32369 0.32187 0.31862 0.29248];
pubSTI = 0.311;

[sti, mti, mtf] = speechTransmissionIndex(h, fs, OperationalSignalLevel=LS, OperationalNoiseLevel=LN);
mtf = table2array(mtf);
mti = table2array(mti);
fprintf('Speech level alone L_S,k (dB): %s\n', sprintf('%.5f ', LS));
fprintf('MTF at 0.63 Hz, MATLAB:   %s\n', sprintf('%.5f ', mtf(1, :)));
fprintf('MTF at 0.63 Hz, A-21:     %s\n', sprintf('%.5f ', pubM063));
fprintf('MTF at 12.5 Hz, MATLAB:   %s\n', sprintf('%.5f ', mtf(14, :)));
fprintf('MTF at 12.5 Hz, A-21:     %s\n', sprintf('%.5f ', pubM125));
fprintf('MTI, MATLAB:              %s\n', sprintf('%.5f ', mti));
fprintf('MTI, A-21:                %s\n', sprintf('%.5f ', pubMTI));
fprintf('STI, MATLAB %.4f; A-21 %.3f (Nishikawa 0.310)\n', sti, pubSTI);

% The same MTF with the masking from the speech intensity of the band below only (as the open MATLAB code of
% github.com/Cieslar-Simon/STI does), against the page's speech-and-noise intensity (its Steps 8 to 11)
Is = 10.^(LS/10);
In = 10.^(LN/10);
Ik = Is + In;
for variant = ["speech and noise", "speech alone"]
    if variant == "speech and noise"
        Lm = 10*log10(Ik);
        Im = Ik;
    else
        Lm = LS;
        Im = Is;
    end
    La = zeros(1, 6);                          % the masking slope against level (the page's Table A.2)
    for k = 1:6
        L = Lm(k);
        if L < 63
            La(k) = 0.5*L - 65;
        elseif L < 67
            La(k) = 1.8*L - 146.9;
        elseif L < 100
            La(k) = 0.5*L - 59.8;
        else
            La(k) = -10;
        end
    end
    Iam = [0, Im(1:6).*10.^(La/10)];
    Irt = 10.^([46 27 12 6.5 7.5 8 12]/10);     % the absolute reception threshold (the page's Table A.3)
    m = mtfPure(h, fs).*(Is./Ik).*(Ik./(Ik + Iam + Irt));
    m = min(m, 1);
    snr = max(min(10*log10(m./(1 - m)), 15), -15);
    mtiV = mean((snr + 15)/30, 1);
    stiV = sum([0.085 0.127 0.230 0.233 0.309 0.224 0.173].*mtiV) ...
        - sum([0.085 0.078 0.065 0.011 0.047 0.095].*sqrt(mtiV(1:6).*mtiV(2:7)));
    fprintf('Masking from %-16s: STI %.4f, MTI %s\n', variant, stiV, sprintf('%.5f ', mtiV));
end

% What the calibration decides: every level shifted by the same offset (a wrong calibration, or a louder or quieter
% talker with the noise in proportion) keeps each band's speech-to-noise ratio, so only masking and the reception
% threshold see it; and the STI without those two terms, which needs no absolute level at all.
fprintf('Offset of every level (dB) and STI:');
for off = [-20 -10 -6 -3 0 3 6 10 20 30 40]
    fprintf('  %+d: %.4f', off, speechTransmissionIndex(h, fs, OperationalSignalLevel=LS + off, ...
        OperationalNoiseLevel=LN + off));
end
fprintf('\nWithout masking and threshold (relative levels only): STI %.4f\n', ...
    speechTransmissionIndex(h, fs, OperationalSignalLevel=LS, OperationalNoiseLevel=LN, ...
    AddOperationalAuditoryContributions=false));
fprintf('Without the noise, with masking and threshold: STI %.4f\n', ...
    speechTransmissionIndex(h, fs, OperationalSignalLevel=LS, AddOperationalAmbientNoise=false));
fprintf('Response alone: STI %.4f\n', speechTransmissionIndex(h, fs, AddOperationalAmbientNoise=false, ...
    AddOperationalAuditoryContributions=false));
end

function m = mtfPure(h, fs)
% MATLAB's MTF of the response alone: the operational noise and the auditory contributions turned off
[~, ~, t] = speechTransmissionIndex(h, fs, AddOperationalAmbientNoise=false, AddOperationalAuditoryContributions=false);
m = table2array(t);
end
