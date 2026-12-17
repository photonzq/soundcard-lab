// A CSV's text split into its time lines (interfaces.md, Section 37) and the lines after them.
function csvSplit(text) {
    const lines = text.split("\r\n");
    let k = 0;
    while (k < lines.length && /^# (written|written_unix|time_zero|time_zero_unix): /.test(lines[k])) k++;
    return {time: lines.slice(0, k), rest: lines.slice(k)};
}
// 1 when the time lines are "written" and "written_unix" (and, with a time zero, "time_zero" and "time_zero_unix"),
// each ISO text a local time with its offset, to the millisecond, that reads back as its Unix seconds.
function timeLinesOk(time, withZero) {
    const keys = withZero ? ["written", "written_unix", "time_zero", "time_zero_unix"] : ["written", "written_unix"];
    if (time.length !== keys.length) return 0;
    for (let i = 0; i < keys.length; i += 2) {
        if (!time[i].startsWith(`# ${keys[i]}: `) || !time[i + 1].startsWith(`# ${keys[i + 1]}: `)) return 0;
        const iso = time[i].slice(`# ${keys[i]}: `.length), unix = time[i + 1].slice(`# ${keys[i + 1]}: `.length);
        if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d\d:\d\d$/.test(iso) || !/^-?\d+\.\d{3}$/.test(unix)) return 0;
        if (Math.abs(Date.parse(iso) / 1000 - Number(unix)) > 5e-4) return 0;
    }
    return 1;
}
