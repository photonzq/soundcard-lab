% Runs in MATLAB the script that frontend/checks/fra_export_check.js writes with --write DIR (fra_5_fit.m) and compares
% its data and its model's response with what that check wrote beside it (expected.json: fra_fit.js's synthesis of
% Eq. 449 at the measurement's frequencies, the data and k); where the Control System Toolbox is there, also the
% response of the model it builds, zpk(z, p, k, 'InputDelay', T), from freqresp, and the frequencies of its frd
% (framework_plan.md, Section 116). A script, so that the script it runs leaves its variables here: set export_dir
% to DIR first.
%
%     export_dir = 'DIR'; run('fra_export_matlab_check.m')

expected = jsondecode(fileread(fullfile(export_dir, 'expected.json')));
run(fullfile(export_dir, 'fra_5_fit.m'));
want = complex(expected.re, expected.im);
data = complex(expected.data_re, expected.data_im);
err_model = max(abs(H_model - want) ./ abs(want));
fprintf('H_model against the synthesis: largest relative difference %.3g, tolerance 1e-12: %s\n', err_model, ...
        string(err_model <= 1e-12));
ok = ~isnan(data);
fprintf('H against the data written: %d of %d points the same double, the missing one NaN: %s\n', ...
        sum(H(ok) == data(ok)), sum(ok), string(all(H(ok) == data(ok)) && all(isnan(H(~ok)))));
fprintf('k against K (2 pi)^(P - Z): relative difference %.3g\n', abs(k / expected.k - 1));
if exist('sys', 'var')
    h = squeeze(freqresp(sys, 2 * pi * f_hz));
    err_sys = max(abs(h - want) ./ abs(want));
    fprintf('zpk with InputDelay, freqresp against the synthesis: largest relative difference %.3g, tolerance 1e-9: %s\n', ...
            err_sys, string(err_sys <= 1e-9));
    fprintf('frd: %d points, its frequencies in Hz the same: %s\n', numel(meas.Frequency), ...
            string(isequal(meas.Frequency(:), f_hz(ok))));
else
    fprintf('No Control System Toolbox: zpk and frd not built\n');
end
