"use strict";
// The absolute time in the header of every CSV a page writes (notes/framework/interfaces.md, Section 37), as the
// gateway writes it (gateway/src/csv_time.cpp): "# written: <ISO local time with its UTC offset>",
// "# written_unix: <Unix seconds>", and for a time series "# time_zero: ..." and "# time_zero_unix: ...", the absolute
// time of the time axis' zero; both forms to the millisecond. A page loads this script before its own and calls
// CsvTime.header(written, timeZero) with times in Unix seconds (CsvTime.now() for the moment of writing).
const CsvTime = (() => {
    const pad = (n, w = 2) => String(n).padStart(w, "0");
    // a time rounded to the millisecond: whole seconds (rounded down) and the milliseconds
    function split(unix) {
        const total = Math.round(unix * 1000);
        const sec = Math.floor(total / 1000);
        return [sec, total - sec * 1000];
    }
    // the sign, then the magnitude's seconds and milliseconds: -0.25 s is "-0.250"
    function unixText(unix) {
        const total = Math.round(unix * 1000), a = Math.abs(total);
        return `${total < 0 ? "-" : ""}${Math.floor(a / 1000)}.${pad(a % 1000, 3)}`;
    }
    // ISO 8601 in the browser's local time, with the offset in force at that time
    function iso(unix) {
        const [sec, ms] = split(unix);
        const d = new Date(sec * 1000 + ms);
        const off = -d.getTimezoneOffset(), a = Math.abs(off);
        return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:` +
            `${pad(d.getMinutes())}:${pad(d.getSeconds())}.${pad(ms, 3)}${off < 0 ? "-" : "+"}${pad(Math.floor(a / 60))}:` +
            `${pad(a % 60)}`;
    }
    function lines(written, timeZero) {
        const out = [`written: ${iso(written)}`, `written_unix: ${unixText(written)}`];
        if (Number.isFinite(timeZero)) out.push(`time_zero: ${iso(timeZero)}`, `time_zero_unix: ${unixText(timeZero)}`);
        return out;
    }
    // the lines with their comment mark, as an array of lines for a page's own join
    function header(written, timeZero, mark = "# ") {
        return lines(written, timeZero).map(line => mark + line);
    }
    return {now: () => Date.now() / 1000, iso, unix: unixText, lines, header};
})();
