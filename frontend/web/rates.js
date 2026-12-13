// The Rate lists of the input and the output (interfaces.md, Section 17.6), on the main page and the Generator page.
// In exclusive mode a list holds the rates the device in use accepts there (the device list's `rates`) and the
// stream's own, the one in use selected; in shared mode it holds the stream's rate alone and is off, since the
// system's mixer sets that rate. A rate chosen reopens the direction on the same device in exclusive mode at that rate
// (the pages' change handlers send it as `rate` with the `input` or `output` message).
"use strict";

const ScmRates = (() => {
    const label = r => {
        const k = r / 1000;
        return (Number.isInteger(k) ? String(k) : k.toFixed(1)) + " kHz";
    };

    // select: the Rate list; stream: the state's input or output (null: none); device: the device list's entry in use
    function fill(select, stream, device) {
        if (!select) return;
        const exclusive = !!stream && stream.share_mode === "exclusive";
        const rates = exclusive && device && Array.isArray(device.rates) ? device.rates.slice() : [];
        if (stream && !rates.includes(stream.rate)) rates.push(stream.rate);
        rates.sort((a, b) => a - b);
        const key = rates.join(",");
        if (select.rateKey !== key && document.activeElement !== select) {
            select.innerHTML = "";
            for (const r of rates) select.add(new Option(label(r), String(r)));
            select.rateKey = key;
        }
        const cur = stream ? String(stream.rate) : "";
        if (document.activeElement !== select && select.value !== cur) select.value = cur;
        const off = !exclusive || rates.length < 2;
        if (select.disabled !== off) select.disabled = off;
        const title = !stream ? "No stream" : exclusive
            ? "The rate the device runs at; the list holds the rates it accepts in exclusive mode"
            : "Shared mode runs at the system's mixing rate; exclusive mode offers the device's own rates";
        if (select.title !== title) select.title = title;
    }

    return {fill, label};
})();
