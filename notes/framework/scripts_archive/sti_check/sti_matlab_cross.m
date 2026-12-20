function sti_matlab_cross(folder)
%STI_MATLAB_CROSS  MATLAB's speechTransmissionIndex (Audio Toolbox R2026a) on the synthetic cases of
%   gen_sti_cross_cases.py, for the cross-check of plan Section 106.11. Reads <folder>/cases.txt and the float32
%   responses beside it, and writes <folder>/matlab_results.csv: one line per case with the STI, the seven MTI and the
%   fourteen modulation transfer values of each octave as MATLAB returns them (octave by octave, 0.63 to 12.5 Hz).
%   The switches follow each case: no levels, the response alone (ambient noise and auditory contributions off); speech
%   without noise, the noise off; relative levels, the auditory contributions off (MATLAB is given the levels plus the
%   case's offset, which only the auditory terms would see).
%   Usage: sti_matlab_cross('<folder>')

lines = splitlines(strtrim(fileread(fullfile(folder, 'cases.txt'))));
out = fopen(fullfile(folder, 'matlab_results.csv'), 'w');
for i = 1:numel(lines)
    p = split(strtrim(lines{i}));
    id = p{1};
    fs = str2double(p{3});
    hasSpeech = p{4} == "1";
    hasNoise = p{5} == "1";
    absolute = p{6} == "1";
    offset = str2double(p{7});
    v = str2double(p(8:21))';
    S = v(1:7) + offset;
    N = v(8:14) + offset;
    fid = fopen(fullfile(folder, p{2}), 'r', 'ieee-le');
    h = fread(fid, inf, 'float32');
    fclose(fid);
    if ~hasSpeech
        [sti, mti, mtf] = speechTransmissionIndex(h, fs, AddOperationalAmbientNoise=false, ...
            AddOperationalAuditoryContributions=false);
    elseif ~hasNoise
        % With AddOperationalAmbientNoise=false MATLAB still puts its default noise level into the masking and the
        % threshold (STI 0.9885 against 0.9254 on r7_L3), so the noise is given at -100 dB, which leaves the speech
        % alone in those terms, as Eq. 435 has it without noise.
        [sti, mti, mtf] = speechTransmissionIndex(h, fs, OperationalSignalLevel=S, ...
            OperationalNoiseLevel=-100*ones(1, 7), AddOperationalAmbientNoise=false, ...
            AddOperationalAuditoryContributions=absolute);
    else
        [sti, mti, mtf] = speechTransmissionIndex(h, fs, OperationalSignalLevel=S, OperationalNoiseLevel=N, ...
            AddOperationalAuditoryContributions=absolute);
    end
    mti = table2array(mti);
    mtf = table2array(mtf);                    % 14 modulation frequencies x 7 octaves
    fprintf(out, '%s,%.8f,%s,%s\n', id, sti, strjoin(compose('%.8f', mti), ','), ...
        strjoin(compose('%.8f', mtf(:)'), ','));
end
fclose(out);
fprintf('%d cases written to matlab_results.csv\n', numel(lines));
end
