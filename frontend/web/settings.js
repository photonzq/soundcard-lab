// The Settings dialog behind the header's gear (notes/framework/interfaces.md, Section 9.7), the same on every page, in
// four sections: the audio interface (the input's and the output's device, mode, rate and buffer, the ASIO drivers
// among the devices with the ASIO Compatible logo beside the lists (framework_plan.md, Section 110.19), Refresh the
// device list, and Open or Reopen for a stream that is not open or whose device was lost), the presets (save, list, load and delete,
// with the load window and the report window; framework_plan.md, Sections 86.8 to 86.16), the display settings
// (display.js), and Shut down. The interface's controls live here alone: the main page's Input and Output panels and the Generator page's
// Output panel show the streams but no longer choose them (framework_plan.md, Section 78).
//
// Loaded on every page after display.js and before the page's own script, which may register what reopening the input
// restarts there (inputLosses) and send requests of its own about a stream (input, sent); header.js, loaded last, gives
// it the page's connection (link) and every state message (state), and says when the connection is lost (lost). The
// dialog is built at load, before header.js wires the information icons, so that its icons are among them. Not modal:
// the gear again, Close or Escape shuts it.
"use strict";

(() => {
    const $ = id => document.getElementById(id);
    const put = (el, prop, v) => { if (el && el[prop] !== v) el[prop] = v; };

    // ---- what the page and the header give it -----------------------------------------------------------------------
    let link = null;    // header.js: {send(message): bool, mine(state, path): bool}
    let state = null;   // the last state message
    const losses = [];  // the pages' functions that list what reopening the input restarts there
    // Who sent the last request about each direction: "dialog", or "page" for a page's own panel (the main page's
    // processing buttons). A reply shows under the part that asked: the dialog's line, or the page's own line.
    const sender = {input: null, output: null};
    let shutDown = false;  // the gateway answered Shut down: nothing more to send

    function send(message, direction, from) {
        if (direction) sender[direction] = from || "dialog";
        if (link && link.send(message)) return true;
        globalThis.ScmHeader?.notSent();  // not dropped in silence: the header says the change was not sent
        return false;
    }
    const mine = (m, path) => (link ? link.mine(m, path) : true);

    // ---- the rate lists (formerly rates.js; interfaces.md, Section 17.6) --------------------------------------------
    // In exclusive mode a list holds the rates the device in use accepts there (the device list's `rates`) and the
    // stream's own, the one in use selected; in shared mode it holds the stream's rate alone and is off, since the
    // system's mixer sets that rate. A rate chosen reopens the direction on the same device in exclusive mode at that
    // rate (the `rate` of the `input` or `output` message).
    const rateLabel = r => {
        const k = r / 1000;
        return (Number.isInteger(k) ? String(k) : k.toFixed(1)) + " kHz";
    };
    function fillRates(select, stream, device) {
        if (!select) return;
        const exclusive = !!stream && stream.share_mode === "exclusive";
        const rates = exclusive && device && Array.isArray(device.rates) ? device.rates.slice() : [];
        if (stream && !rates.includes(stream.rate)) rates.push(stream.rate);
        rates.sort((a, b) => a - b);
        const key = rates.join(",");
        if (select.rateKey !== key && document.activeElement !== select) {
            select.innerHTML = "";
            for (const r of rates) select.add(new Option(rateLabel(r), String(r)));
            select.rateKey = key;
        }
        const cur = stream ? String(stream.rate) : "";
        if (document.activeElement !== select && select.value !== cur) select.value = cur;
        put(select, "disabled", !exclusive || rates.length < 2);
        put(select, "title", !stream ? "No stream" : stream.asio
            ? "The rate the ASIO driver runs at; the list holds the rates it accepts"
            : exclusive
            ? "The rate the device runs at; the list holds the rates it accepts in exclusive mode"
            : "Shared mode runs at the system's mixing rate; exclusive mode offers the device's own rates");
    }

    // ---- the buffer lists (framework_plan.md, Section 110.19, D6) ---------------------------------------------------
    // On an ASIO driver a list holds the driver's buffer sizes in frames (the device list's `sizes`), the size in use
    // selected, the same in both directions; otherwise the buffer asked in milliseconds, Default for the mode's own,
    // the one asked selected (the stream's `buffer_asked_ms`, 0 for Default). The size in use is in the list's title.
    // A size chosen reopens that direction with it, an ASIO driver both directions (the `buffer` of the `input` or
    // `output` message: ms, frames on a driver, -1 for the default).
    const BUFFER_MS = [1, 2, 3, 5, 10, 20, 50, 100, 200, 500];
    const msText = v => String(Math.round(v * 1000) / 1000);
    function fillBuffers(select, stream, device) {
        if (!select) return;
        const asio = !!stream && !!stream.asio;
        let items;
        if (asio) {
            const sizes = device && Array.isArray(device.sizes) ? device.sizes.slice() : [];
            if (!sizes.includes(stream.buffer_frames)) sizes.push(stream.buffer_frames);
            sizes.sort((a, b) => a - b);
            items = sizes.map(n => [String(n), `${n} frames` +
                                   (device && n === device.preferred_size ? " (preferred)" : "")]);
        } else {
            const ms = BUFFER_MS.slice();
            const asked = stream ? Number(stream.buffer_asked_ms) || 0 : 0;
            if (asked > 0 && !ms.includes(asked)) ms.push(asked);
            ms.sort((a, b) => a - b);
            items = [["-1", "Default"]].concat(ms.map(v => [String(v), `${msText(v)} ms`]));
        }
        const key = items.map(x => x.join(":")).join(",");
        if (select.bufferKey !== key && document.activeElement !== select) {
            select.innerHTML = "";
            for (const [v, t] of items) select.add(new Option(t, v));
            select.bufferKey = key;
        }
        const cur = !stream ? "" : asio ? String(stream.buffer_frames)
                                        : (Number(stream.buffer_asked_ms) > 0 ? String(stream.buffer_asked_ms) : "-1");
        if (document.activeElement !== select && select.value !== cur) select.value = cur;
        put(select, "disabled", !stream);
        const inUse = stream && stream.rate > 0
            ? `${stream.buffer_frames} frames = ${msText(1000 * stream.buffer_frames / stream.rate)} ms` : "";
        put(select, "title", !stream ? "No stream" : asio
            ? `The ASIO driver's buffer: ${inUse}; the list holds the sizes the driver accepts`
            : `The buffer asked; in use: ${inUse}`);
    }

    // ---- the markup -------------------------------------------------------------------------------------------------
    // cls: an extra class of the bubble, info-wide for a long note that would otherwise scroll (style.css)
    const info = (id, text, cls = "") => `<button type="button" class="info" id="${id}-i" data-info="${id}" ` +
        `aria-label="Information">&#xE946;</button><span id="${id}" class="info-pop${cls ? " " + cls : ""}" ` +
        `popover="manual">${text}</span>`;
    // a long note's parts, inline elements that style.css lays out as blocks (the note sits inside a heading): a head,
    // a line of text, and a bulleted item whose wrapped lines hang under its first word
    const nHead = s => `<span class="info-head">${s}</span>`;
    const nText = s => `<span class="info-text">${s}</span>`;
    const nItem = s => `<span class="info-item">\u2022 ${s}</span>`;
    const D = globalThis.ScmDisplay;
    const redrawChoice = v => `<option value="${v}">${v ? `${v} frames/s` : "Automatic"}</option>`;
    const built = !!(document.body && typeof document.body.insertAdjacentHTML === "function" &&
                     document.querySelector && document.querySelector(".header-end"));
    if (built) {
        // the gear before the output indicator; header.js puts the acquisition summary and its Clear before the gear,
        // right after the status line (interfaces.md, Section 8.3)
        document.getElementById("hdr-output").insertAdjacentHTML("beforebegin",
            '<button type="button" id="hdr-settings-open" class="hdr-icon" title="Settings" ' +
            'aria-label="Settings">&#xE713;</button>');
        document.body.insertAdjacentHTML("beforeend",
            '<dialog id="hdr-settings" class="floating settings-dialog" aria-labelledby="hdr-settings-title">' +
            // the title takes the focus when the dialog opens (autofocus), not the information icon after it, whose
            // bubble header.js shows on focus (ui_audit.md, the bubble that opened with seven dialogs)
            '<h2><span id="hdr-settings-title" tabindex="-1" autofocus>Settings</span></h2>' +
            // the note in short sentences under three heads, a line each (the user: the earlier single paragraph was
            // too hard to read); inline markup only, as it sits inside the heading
            '<h3>Audio interface' + info("set-audio-about",
                nText("<b>Choosing anything here reopens that stream.</b> The engine closes the device and opens " +
                      "it again as chosen. Input and Output each have four lists: the device, the mode, the rate and " +
                      "the buffer.") +
                nHead("Mode") +
                nItem("Shared lets other programs use the device at the same time. The sound passes through the " +
                      "system's mixer (on Linux, PipeWire) at the mixer's rate, so the rate list shows that one rate " +
                      "and is greyed out.") +
                nItem("Shared, raw is the input's Shared on Windows without Windows' processing of the input (its " +
                      "effects).") +
                nItem("Exclusive gives this program the device alone, and the rate list offers every rate the " +
                      "device accepts.") +
                nItem("On Linux a sound card opens only in Exclusive; Shared uses PipeWire's default device.") +
                nHead("Buffer") +
                nText("The buffer list asks the device for a buffer of that many milliseconds; Default leaves it " +
                      "to the mode. What the number means depends on how the engine waits for the device:") +
                nItem("In event-driven Exclusive mode on Windows it is one device period. Windows raises a request " +
                      "below the device's shortest period to that period.") +
                nItem("Timer-driven, it is the buffer the engine polls, 200 ms by default.") +
                nItem("On Linux, event-driven, it is one period, with three or four periods buffered.") +
                nText("The list's tooltip shows the size in use.") +
                nHead("Buttons") +
                nItem("Open input and Open output open a stream when none is open.") +
                nItem("Reopen input and Reopen output open it again after its device was unplugged or failed, with " +
                      "the device and the mode shown.") +
                nItem("When both were lost, one button, Reopen input and output, opens the input and then the " +
                      "output again.") +
                nItem("Refresh the device list looks for devices again, for one plugged in after the engine " +
                      "started."), "info-wide") + '</h3>' +
            '<div class="settings-audio">' +
            '<div class="form settings-form">' +
            '<label for="in-device">Input</label><select id="in-device"></select>' +
            '<span></span><span class="settings-pair"><select id="in-mode" aria-label="Input mode">' +
            '<option value="raw" title="Shared with other programs, with Windows\' processing (effects) bypassed">' +
            'Shared, raw</option>' +
            '<option value="default" title="Shared with other programs, through the effects Windows applies to the ' +
            'device">Shared</option>' +
            '<option value="exclusive" title="This program alone uses the device, without Windows\' mixing or ' +
            'effects">Exclusive</option>' +
            '<option value="asio" title="Both directions on the ASIO driver chosen in a device list" hidden ' +
            'disabled>ASIO</option>' +
            '</select>' +
            '<select id="in-rate" aria-label="Input rate"></select>' +
            '<select id="in-buffer" aria-label="Input buffer"></select></span>' +
            '<span class="small">Active' + info("set-active-about",
                nHead("Active channels") +
                nText("The channels every page offers: the scope's and the spectrum's ticks, the pages' channel " +
                      "lists and the correlation page's entries choose among them.") +
                nItem("A channel in use that is made inactive goes on as set, marked (not active) where it is " +
                      "chosen.") +
                nItem("Each device keeps its own list; a device seen for the first time has every channel " +
                      "active. One input stays active.") +
                nItem("The lists are kept on the computer that runs the program and come back at its next " +
                      "start, the same for every browser.") +
                nItem("The outputs' list decides only the correlation page's output pairs."), "info-wide") +
            '</span><span id="in-active" class="plot-chs settings-active"></span>' +
            '<label for="out-device">Output</label><select id="out-device"></select>' +
            '<span></span><span class="settings-pair"><select id="out-mode" aria-label="Output mode">' +
            '<option value="shared">Shared</option><option value="exclusive">Exclusive</option>' +
            '<option value="asio" title="Both directions on the ASIO driver chosen in a device list" hidden ' +
            'disabled>ASIO</option>' +
            '</select>' +
            '<select id="out-rate" aria-label="Output rate"></select>' +
            '<select id="out-buffer" aria-label="Output buffer"></select></span>' +
            '<span class="small">Active</span><span id="out-active" class="plot-chs settings-active"></span>' +
            '</div>' +
            // the ASIO Compatible logo beside the lists while they hold a driver, as Steinberg's Usage Guidelines ask
            // of a dialog that enables ASIO (Section 1 f); the artwork unaltered, its trademark line its own. Its file
            // is named in data-src and asked for only when the logo first shows (update): a browser fetches an
            // image's src even inside a hidden element, and a build whose engine offers no ASIO driver leaves the
            // file out (framework_plan.md, Section 110.22)
            '<span id="asio-mark" class="asio-mark" hidden>' +
            '<img id="asio-logo" data-src="/static/asio-compatible-logo.png" width="80" ' +
            'alt="ASIO Compatible. ASIO is a registered trademark of Steinberg Media Technologies GmbH.">' +
            info("set-asio-about",
                nHead("ASIO\u00ae") +
                nText("The device lists show each ASIO driver on the engine's computer as \u201cASIO:\u201d " +
                      "followed by its name.") +
                nItem("Choosing a driver in either list opens it for both the input and the output, with all its " +
                      "channels. Both mode lists then show ASIO, the rate lists show the rates the driver accepts, " +
                      "and the buffer lists show its buffer sizes in frames, the same in both directions.") +
                nItem("Choosing a Windows device or a mode in either list closes the driver. That direction opens " +
                      "as chosen; the other goes back to the device and mode it used before the driver, or else to " +
                      "Windows' default device.") +
                nItem("Opening or closing a driver stops the tone and the signal sources.") +
                nText("ASIO is a registered trademark of Steinberg Media Technologies GmbH."), "info-wide") +
            '</span>' +
            '</div>' +
            // Android: shared streams in AAudio's low-latency mode (code 101; framework_plan.md, Section 159.32), on a
            // line of its own under the device lists, outside the .settings-audio flex row, which squeezed it beside
            // the grid (Section 159.50)
            '<p id="lowlat-line" class="small" hidden><label><input type="checkbox" id="lowlat" checked> ' +
            'Low latency in shared mode</label>' + info("lowlat-about",
                "Ticked, as by default, a shared stream opens in Android's low-latency mode: short bursts and little " +
                "buffering in Android's mixer, so less latency. Unticked, it opens in Android's ordinary mode, with " +
                "larger buffers that are easier on the battery. Changing it reopens the shared streams that are " +
                "open; an exclusive stream always uses the low-latency mode.") + '</p>' +
            // how the engine chose the devices at start (framework_plan.md, Sections 185.10 to 185.13), on a line
            // of its own that keeps its room when empty
            '<p class="small start-line"><span id="dev-start" class="msg-line"></span>' + info("dev-start-about",
                nText("When the engine starts with no device named, it rates the interfaces it finds and opens the " +
                      "best, at the highest rate its input and output both accept.") +
                nHead("The rating") +
                nItem("An interface with an input and an output comes first, then one that opens in exclusive " +
                      "mode or on its ASIO driver.") +
                nItem("Then the highest rate, the most bits, the most input channels and the most output " +
                      "channels, as the drivers state them; at a tie an ASIO driver, then the system's default.") +
                nItem("The device lists above are in that order, the best first.") +
                nHead("Your pick") +
                nItem("A device, mode, rate or buffer chosen here is kept, and the next start reopens it when it " +
                      "is plugged in; otherwise the best interface stays."), "info-wide") + '</p>' +
            '<div class="buttons"><button type="button" id="dev-refresh">Refresh the device list</button>' +
            '<button type="button" id="in-reopen" disabled>Open input</button>' +
            '<button type="button" id="out-reopen" disabled>Open output</button>' +
            '<button type="button" id="both-reopen" hidden disabled>Reopen input and output</button></div>' +
            '<p id="dev-reply" class="small msg-line"></p>' +
            '<p id="dev-refresh-note" class="small msg-line"></p>' +
            '<h3>Presets' + info("set-presets-about",
                "A preset is a file of the settings that decide what is measured: the audio interface by its name " +
                "and mode, the input's controls and filter, the Generator, the scope, the spectrum with its views, " +
                "the spectrogram, the measurements, the lock-in, the meters, the FRA, the sweeps and the impedance. " +
                "It leaves out paths, the plots' layout, the calibration and the recording options. Save preset " +
                "writes one into the data folder's presets folder, under the name given; Download the current " +
                "settings gives the same file through the browser without saving it. Every snapshot saves one in its " +
                "folder too, and the list holds both. Load opens the one chosen, From a file one from this computer: " +
                "a window then lists its sections, each ticked, and loads those left ticked. What the interface in " +
                "use cannot take (a device not present, a frequency at or above half the rate, an input or output " +
                "it lacks) is skipped and listed in a report, also written in the gateway's and the browser's " +
                "console. A file written by hand may hold only some sections, and a paths section that names the " +
                "data folder, a calibration, an impedance set or the files of the Generator's tables.") + '</h3>' +
            '<div class="form settings-form">' +
            '<label for="pre-name">Name</label><input id="pre-name" type="text" placeholder="preset-date-time">' +
            '<label for="pre-note">Note</label><input id="pre-note" type="text">' +
            '</div>' +
            '<div class="buttons"><button type="button" id="pre-save">Save preset</button>' +
            '<a id="pre-download" href="/api/preset/current.json" download>Download the current settings</a></div>' +
            '<div class="form settings-form"><label for="pre-list">Saved</label><select id="pre-list"></select></div>' +
            '<div class="buttons"><button type="button" id="pre-load" disabled>Load&hellip;</button>' +
            '<button type="button" id="pre-file-open">From a file&hellip;</button>' +
            '<input type="file" id="pre-file" accept=".json,application/json" hidden>' +
            '<button type="button" id="pre-delete" disabled>Delete&hellip;</button></div>' +
            '<p id="pre-reply" class="small msg-line"></p>' +
            (D ? '<h3>Display' + info("hdr-display-about",
                "Theme sets the pages' colours: System follows the light or dark setting that the browser reports, " +
                "which is the system's unless the browser's own appearance setting says otherwise; Light and Dark " +
                "keep that theme whatever the system says. The dark theme takes the dark values of Windows 11 apps " +
                "and the light shades of your Windows accent; the trace colours stay as they are. " +
                "Plot redraws limits how often each page draws its plots, to lower the processor's load: Automatic " +
                "draws at most once per screen refresh, and 30, 20, 15 or 10 frames/s at most that often. The " +
                "measurements and the saved data keep their own rates, and a plot shows the newest data at its " +
                "next drawing. Low-power drawing draws each canvas at one pixel per CSS pixel; on a high-density " +
                "screen this makes plot lines and text less sharp. Spectrogram drawing sets how the main page " +
                "draws its spectrogram: WebGL draws it on the graphics processor, each pixel row showing the " +
                "largest level of the rows that fall into it; 2D canvas draws it as before, the nearest row for each " +
                "pixel row; Automatic takes WebGL where the browser draws WebGL on a graphics processor and the 2D " +
                "canvas elsewhere. 3D drawing sets the same for the slices of the 3D views, the 3D waterfall " +
                "window's and the FRA page's decay views: WebGL also draws their perspective view, which the 2D " +
                "canvas cannot. The settings hold for every page of this gateway in this browser.") + '</h3>' +
                '<div class="form"><label for="hdr-theme">Theme</label><select id="hdr-theme">' +
                '<option value="system">System</option><option value="light">Light</option>' +
                '<option value="dark">Dark</option></select>' +
                '<label for="hdr-redraw">Plot redraws</label><select id="hdr-redraw">' +
                D.REDRAW_CHOICES.map(redrawChoice).join("") + '</select>' +
                '<label for="hdr-lowpower">Low-power drawing</label><input type="checkbox" id="hdr-lowpower">' +
                '<label for="hdr-gl">Spectrogram drawing</label><select id="hdr-gl">' +
                '<option value="auto">Automatic</option><option value="2d">2D canvas</option>' +
                '<option value="webgl">WebGL</option></select>' +
                '<label for="hdr-wfgl">3D drawing</label><select id="hdr-wfgl">' +
                '<option value="auto">Automatic</option><option value="2d">2D canvas</option>' +
                '<option value="webgl">WebGL</option></select></div>'
                : '') +
            '<h3>Engine' + info("set-engine-about",
                "Shut down stops the engine and the gateway, each as on its own Ctrl+C: the output ramps down and " +
                "the audio settings are put back. It asks first. Every page then loses its connection, and this page " +
                "stops trying to connect: start the program again on its computer, then reload the page.") + '</h3>' +
            '<div class="buttons"><button type="button" id="shutdown">Shut down&hellip;</button></div>' +
            '<p id="shutdown-msg" class="small msg-line"></p>' +
            // the licences that the package carries, copied into the pages by its build (framework_plan.md, 166.8)
            '<p class="small"><a id="hdr-licences" href="/static/licenses/index.html" target="_blank" ' +
            'rel="noopener">Licences</a><span id="hdr-version"></span></p>' +
            '<div class="buttons dialog-buttons"><button id="hdr-settings-close" type="button">Close</button></div>' +
            '</dialog>' +
            // the load window and the report window (framework_plan.md, Section 86.13): not modal, Close or Escape
            '<dialog id="pre-load-dialog" class="floating settings-dialog" aria-labelledby="pre-load-title">' +
            '<h2><span id="pre-load-title">Load preset</span></h2>' +
            '<p id="pre-load-about" class="small"></p>' +
            '<div id="pre-sections" class="form settings-form"></div>' +
            '<p id="pre-load-line" class="small msg-line"></p>' +
            '<div class="buttons dialog-buttons"><button type="button" id="pre-go" class="button-primary">Load</button>' +
            '<button type="button" id="pre-load-close">Close</button></div>' +
            '</dialog>' +
            '<dialog id="pre-report" class="floating settings-dialog" aria-labelledby="pre-report-title">' +
            '<h2><span id="pre-report-title">Preset loaded</span></h2>' +
            '<div id="pre-report-list" class="small"></div>' +
            '<div class="buttons dialog-buttons"><button type="button" id="pre-report-close">Close</button></div>' +
            '</dialog>');
    }

    // ---- the dialog: opening and closing ----------------------------------------------------------------------------
    const dlg = $("hdr-settings"), gear = $("hdr-settings-open");
    if (dlg && gear) {
        gear.addEventListener("click", () => {
            if (dlg.open) { dlg.close(); return; }
            if (state) showState(state);
            dlg.show();
            const b = gear.getBoundingClientRect(), r = dlg.getBoundingClientRect();
            dlg.style.left = Math.round(Math.max(8, Math.min(b.right - r.width, innerWidth - r.width - 8))) + "px";
            dlg.style.top = Math.round(Math.max(8, Math.min(b.bottom + 6, innerHeight - r.height - 8))) + "px";
        });
        $("hdr-settings-close")?.addEventListener("click", () => dlg.close());
        document.addEventListener?.("keydown", e => {
            if (e.key === "Escape" && !e.defaultPrevented && dlg.open) dlg.close();
        });
    }

    // ---- the display settings (display.js) --------------------------------------------------------------------------
    // How often the plots are redrawn at most, and low-power drawing; they hold for every page of the gateway in this
    // browser, and a change reaches the other open pages at once.
    const redraw = $("hdr-redraw"), low = $("hdr-lowpower"), glSel = $("hdr-gl"), wfSel = $("hdr-wfgl");
    const themeSel = $("hdr-theme");  // the theme (framework_plan.md, Section 165.7), kept by this browser
    if (D && redraw && low) {
        const showDisplay = () => {
            if (redraw.value !== String(D.settings.redraw)) redraw.value = String(D.settings.redraw);
            if (low.checked !== D.settings.lowPower) low.checked = D.settings.lowPower;
            if (glSel && glSel.value !== D.settings.gl) glSel.value = D.settings.gl;
            if (wfSel && wfSel.value !== D.settings.wf) wfSel.value = D.settings.wf;
            if (themeSel && themeSel.value !== D.settings.theme) themeSel.value = D.settings.theme;
        };
        showDisplay();
        D.onChange(showDisplay);
        redraw.addEventListener("change", () => D.set({redraw: parseInt(redraw.value, 10) || 0}));
        low.addEventListener("change", () => D.set({lowPower: low.checked}));
        if (glSel) glSel.addEventListener("change", () => D.set({gl: glSel.value}));
        if (wfSel) wfSel.addEventListener("change", () => D.set({wf: wfSel.value}));
        if (themeSel) themeSel.addEventListener("change", () => D.set({theme: themeSel.value}));
    }

    // ---- the audio interface ----------------------------------------------------------------------------------------
    // On Linux (interfaces.md, Section 27) the input has no raw or Windows-processed shared mode: shared mode is
    // PipeWire's PCM "default" and takes no other device, and a card opens only in exclusive mode (Section 27.3). On
    // Android (Section 27.6) the input has both shared modes, Android's unprocessed preset as raw and its processed one
    // as default, exclusive mode is AAudio's MMAP path, which AAudio grants or turns into shared mode when the stream
    // opens, and a mode is sent without a device, as on Windows. The gateway names its platform in the state's
    // `platform`.
    const onLinux = m => !!(m && m.platform === "linux");
    const onAndroid = m => !!(m && m.platform === "android");
    const platformOf = m => (onLinux(m) ? "linux" : onAndroid(m) ? "android" : "windows");
    const isCard = d => !!d && (d.rate === 0 || String(d.id).startsWith("hw:"));
    function cardId(list, id) {
        const d = list.find(x => x.id === id);
        return d ? isCard(d) : String(id).startsWith("hw:");
    }
    // The Mode lists' words on Linux and on Android; the choices keep the one set of names, "Shared, raw", "Shared" and
    // "Exclusive" (ui_audit.md, MAIN-19), and on Windows the lists keep the words of the markup above.
    const LINUX_MODES = {
        "in-mode": {default: ["Shared", "Shared with other programs through PipeWire's default input"],
                    exclusive: ["Exclusive", "This program alone uses the card, which it opens directly"]},
        "out-mode": {shared: ["Shared", "Shared with other programs through PipeWire's default output"],
                     exclusive: ["Exclusive", "This program alone uses the card, which it opens directly"]}};
    const ANDROID_MODES = {
        "in-mode": {raw: ["Shared, raw",
                          "Shared with other apps, without Android's processing (its unprocessed input)"],
                    default: ["Shared", "Shared with other apps, processed by Android for voice recognition"],
                    exclusive: ["Exclusive", "This program alone uses the input, through AAudio's low-latency path; " +
                                             "Android may open it shared instead"]},
        "out-mode": {shared: ["Shared", "Shared with other apps through Android's mixer"],
                     exclusive: ["Exclusive",
                                 "This program alone uses the output, through AAudio's low-latency path; " +
                                 "Android may open it shared instead"]}};
    const MODE_WORDS = {linux: LINUX_MODES, android: ANDROID_MODES};
    let modesOf = "windows";  // the platform whose words the lists hold: the markup's, Windows', at first
    function wordModes(platform) {
        if (platform === modesOf) return;
        const words = MODE_WORDS[platform];
        for (const id of Object.keys(LINUX_MODES)) for (const o of $(id).options) {
            if (o.windowsWords === undefined) o.windowsWords = [o.text, o.title];
            [o.text, o.title] = (words && words[id][o.value]) || o.windowsWords;
            if (o.value === "raw") o.hidden = platform === "linux";
        }
        modesOf = platform;
    }
    // The device a mode is sent with on Linux: PipeWire's "default" for shared mode; for exclusive mode the card
    // selected in the list, else the first card that accepts a format in exclusive mode. (On Windows an empty device
    // keeps the one in use; on Linux that would send the card with shared mode, or "default" with exclusive mode, which
    // the engine refuses.)
    function linuxDevice(list, select, exclusive) {
        if (!exclusive) {
            const d = list.find(x => !isCard(x));
            return d ? d.id : "default";
        }
        const chosen = list.find(x => x.id === select.value);
        if (isCard(chosen)) return chosen.id;
        const card = list.find(x => isCard(x) && x.exclusive) || list.find(isCard);
        return card ? card.id : "";
    }

    // The device lists (Section 17.6): filled from the engine's list, the endpoint in use selected; rebuilt only when
    // the list changes, and not set while the user has the list open. Each list's title is the full endpoint name,
    // which a narrow list cuts off and which often differs only in its brackets (usability review 4.7). An ASIO driver
    // (the device list's backend "asio"; framework_plan.md, Section 110.19) is "ASIO: " and its name, as the engine
    // names a stream on it, the prefix showing even where the list cuts the name off.
    const isAsio = d => !!d && d.backend === "asio";
    const deviceLabel = d => (isAsio(d) ? "ASIO: " + d.name : d.name + (d.default ? " (default)" : ""));
    const deviceKey = {};
    // The devices in the order of the rating of interfaces, the best first (the device list's `order`; framework_plan.md,
    // Section 185.10); a list without it keeps its own order.
    const ranked = list => list.slice().sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
    function fillDevices(select, list) {
        const key = JSON.stringify(list.map(d => [d.id, d.name, d.default, d.backend, d.order]));
        if (key !== deviceKey[select.id] && document.activeElement !== select) {
            select.innerHTML = "";
            for (const d of ranked(list)) select.add(new Option(deviceLabel(d), d.id));
            deviceKey[select.id] = key;
        }
        const used = list.find(d => d.in_use);
        if (used && document.activeElement !== select && select.value !== used.id) select.value = used.id;
        const shown = list.find(d => d.id === select.value);
        put(select, "title", shown ? (isAsio(shown) ? `${shown.name}, an ASIO driver` : shown.name) : "");
        return used || null;
    }

    // The mode a direction used last off an ASIO driver: the mode a Windows device chosen in the device list opens in
    // while the lists show ASIO (else the engine's own default, exclusive).
    const lastMode = {input: null, output: null};
    const inputModeOf = s => (s.share_mode === "exclusive" ? "exclusive"
                                                            : (s.processing && s.processing.raw_active ? "raw" : "default"));
    // The rate to ask of a driver chosen: the stream's own if the driver accepts it, else the rate it runs at (0).
    const asioRate = (d, s) => (s && d && Array.isArray(d.rates) && d.rates.includes(s.rate) ? s.rate : 0);
    // Whether the lists hold an ASIO driver: the ASIO Compatible logo is shown beside them then.
    const anyAsio = dv => (dv.inputs || []).some(isAsio) || (dv.outputs || []).some(isAsio);

    // Open / Reopen (plan Sections 61 and 62): enabled while a stream is lost or failed, the engine running on with its
    // results ("Reopen"), and while none is open and the device list holds a device ("Open"); it opens the device
    // selected in the list, in the mode shown, as choosing it there does: the list cannot, since a device already
    // selected changes nothing when chosen again.
    const streamGone = s => !!s && (s.state === "device lost" || s.state === "error");
    function showReopen(button, s, devices, words) {
        if (!button) return;
        put(button, "disabled", !(streamGone(s) || (!s && (devices || []).length > 0)));
        put(button, "textContent", (s ? "Reopen " : "Open ") + words);
    }

    // What the reply to an input or output request is (generator.cpp, input_message and output_message; the engine's
    // replies to codes 60 to 62 and 64): "error" for a refusal or a failure ("no engine", "reopen failed; input as
    // before", "ASIO failed; see the console", "reopen failed; ASIO as before", "switching the enhancements off needs
    // your consent", "write refused", "status 3"), "warning" for "no
    // effect on device; undone", "" for "reopening the input" while the engine reopens it (usability review 5.3), and
    // null for a plain confirmation ("input shared, raw", "output exclusive", "input and output reopened" or "output
    // and input reopened" when a new rate reopened both directions of one card, "enhancements off", "enhancements
    // restored", "Windows' sound settings opened on the engine's computer"), which is not shown.
    function replyKind(text) {
        const t = text || "";
        if (!t) return null;
        if (/^(input (exclusive|shared, default|shared, raw|and output reopened)|output (exclusive|shared|and input reopened)|enhancements (off|restored)|Windows' sound settings opened)/.test(t))
            return null;
        if (t === "reopening the input") return "";
        if (/undone$/.test(t)) return "warning";
        return "error";
    }

    // The refresh: the dialog notes the list's count of refreshes and says what the new list holds once it comes, on a
    // line of its own for 6 s (ui_audit.md, MAIN-4).
    let refreshAsked = null, refreshNote = null;

    // The program's build, after the Licences link (framework_plan.md, Section 38.12): "soundcardlab build 1919
    // (04e9c2c7)", ", changed sources" for a build from sources not committed, ", an unnumbered build" without a number.
    function versionText(p) {
        if (!p || typeof p !== "object") return "";
        const commit = p.commit ? ` (${p.commit}${p.dirty ? ", changed sources" : ""})` : "";
        return " · soundcardlab" + (p.build > 0 ? ` build ${p.build}` : ", an unnumbered build") + commit;
    }
    function showState(m) {
        if (!dlg) return;
        put($("hdr-version"), "textContent", versionText(m.program));
        const dv = m.devices || {inputs: [], outputs: []};
        const linux = onLinux(m), android = onAndroid(m);
        wordModes(platformOf(m));
        showReopen($("in-reopen"), m.input, dv.inputs, "input");
        showReopen($("out-reopen"), m.output, dv.outputs, "output");
        // both streams lost (plan Section 61.5, case A, the user's choice): one button reopens both, in place of the
        // two, whatever devices they were on
        const bothLost = streamGone(m.input) && streamGone(m.output);
        put($("both-reopen"), "hidden", !bothLost);
        put($("both-reopen"), "disabled", !bothLost);
        put($("in-reopen"), "hidden", bothLost);
        put($("out-reopen"), "hidden", bothLost);
        // the input: also without a stream, so that one can be chosen (ui_audit.md, MAIN-20)
        const inDevice = $("in-device"), inMode = $("in-mode");
        const usedIn = fillDevices(inDevice, dv.inputs);
        fillRates($("in-rate"), m.input || null, usedIn);
        fillBuffers($("in-buffer"), m.input || null, usedIn);
        // ASIO in the mode lists only while a driver serves the streams (framework_plan.md, Section 110.19): it is
        // chosen in a device list, not here
        const inAsio = !!(m.input && m.input.asio), outAsio = !!(m.output && m.output.asio);
        if (m.input) {
            const p = m.input.processing;
            const mode = inAsio ? "asio" : inputModeOf(m.input);
            if (!inAsio) lastMode.input = mode;
            if (document.activeElement !== inMode && inMode.value !== mode) inMode.value = mode;
            // Raw is offered where the device states it (known for the device in use); exclusive where it accepts a
            // format, on Linux where a card of the list does, on Android always (AAudio decides when it opens).
            const exclusive = m.input.share_mode === "exclusive";
            const exclusiveOk = android || (linux ? exclusive || dv.inputs.some(d => isCard(d) && d.exclusive)
                                                  : inAsio || !(usedIn && !usedIn.exclusive));
            if (document.activeElement !== inMode) {
                for (const o of inMode.options) {
                    if (o.value === "raw") put(o, "disabled", !!(p && !p.raw_supported && !exclusive));
                    if (o.value === "exclusive") put(o, "disabled", !exclusiveOk);
                }
            }
        }
        for (const o of inMode.options) if (o.value === "asio") { put(o, "hidden", !inAsio); put(o, "disabled", !inAsio); }
        // the output
        const outMode = $("out-mode"), out = m.output;
        const usedOut = fillDevices($("out-device"), dv.outputs);
        fillRates($("out-rate"), out || null, usedOut);
        fillBuffers($("out-buffer"), out || null, usedOut);
        // Android: the low-latency checkbox, as the streams' status gives it (on by default, before any stream opens)
        put($("lowlat-line"), "hidden", !android);
        if (android && document.activeElement !== $("lowlat")) {
            const st = out || m.input;
            put($("lowlat"), "checked", st ? !!st.low_latency : true);
        }
        if (out) {
            const mode = outAsio ? "asio" : out.share_mode;
            if (!outAsio) lastMode.output = mode;
            if (document.activeElement !== outMode && outMode.value !== mode) outMode.value = mode;
            const exclusiveOk = android || (linux ? out.share_mode === "exclusive" ||
                                                        dv.outputs.some(d => isCard(d) && d.exclusive)
                                                  : outAsio || !(usedOut && !usedOut.exclusive));
            if (document.activeElement !== outMode)
                for (const o of outMode.options) if (o.value === "exclusive") put(o, "disabled", !exclusiveOk);
        }
        for (const o of outMode.options) if (o.value === "asio") { put(o, "hidden", !outAsio); put(o, "disabled", !outAsio); }
        // the start's line: the interface the rating opened, by its endpoints' names, and what became of the pick
        // kept from the last run (framework_plan.md, Sections 185.11 and 185.13)
        const st = dv.start, line = $("dev-start");
        let said = "";
        if (st && st.rated) {
            const names = [];
            for (const list of [dv.inputs || [], dv.outputs || []]) {
                const d = ranked(list).find(x => x.interface === st.interface && st.interface > 0);
                const label = d ? (isAsio(d) ? "ASIO: " + d.name : "\u201c" + d.name + "\u201d") : "";
                if (label && !names.includes(label)) names.push(label);
            }
            said = "At start: " + (names.length ? names.join(" and ") + ", the best interface found"
                                              : "the default devices, as no rated interface opened") +
                   (st.rate ? ", at " + rateLabel(st.rate) : "") + (st.kept ? " \u00b7 " + st.kept : "");
        }
        put(line, "textContent", said);
        put(line, "title", said);
        // the logo's file asked for when the logo first shows, so never in a build without ASIO (Section 110.22)
        const asioListed = anyAsio(dv), logo = $("asio-logo");
        if (asioListed && !logo.src) logo.src = logo.dataset.src;
        put($("asio-mark"), "hidden", !asioListed);
        // the replies to this dialog's requests: the input's and the output's on one line, coloured by the worse
        const parts = [];
        for (const [dir, path] of [["input", "input_message"], ["output", "output_message"]]) {
            if (sender[dir] === "page") continue;  // the page's own panel asked: its reply shows there
            const t = mine(m, path) ? m[path] || "" : "", kind = replyKind(t);
            if (t && kind !== null) parts.push({t, kind});
        }
        const reply = $("dev-reply"), text = parts.map(x => x.t).join(" · ");
        put(reply, "textContent", text);
        put(reply, "title", text);
        put(reply, "className", "small msg-line" + (parts.some(x => x.kind === "error") ? " status-error"
            : parts.some(x => x.kind === "warning") ? " status-warning" : ""));
        if (refreshAsked !== null && m.devices && m.devices.refreshes > refreshAsked) {
            refreshNote = {text: `Device list refreshed: ${dv.inputs.length} inputs, ${dv.outputs.length} outputs.`,
                           at: Date.now()};
            refreshAsked = null;
        }
        showActive("in", m.input, m.active && m.active.inputs, m.active && m.active.input_device);
        showActive("out", m.output, m.active && m.active.outputs, m.active && m.active.output_device);
        const note = refreshNote && Date.now() - refreshNote.at < 6000 ? refreshNote.text : "";
        put($("dev-refresh-note"), "textContent", note);
        put($("dev-refresh-note"), "title", note);
        for (const id of ["in-device", "in-mode", "out-device", "out-mode", "dev-refresh"])
            put($(id), "disabled", false);
    }
    // The active channels (framework_plan.md, Section 145.12): a box per channel of the stream open, ticked when the
    // gateway's list for its device holds it; built again when the count, the device or the list changes, never while
    // one of its boxes has the focus. One input stays active.
    const activeBuilt = {in: "", out: ""};
    function showActive(dir, stream, list, device) {
        const box = $(dir + "-active");
        if (!box) return;
        const n = stream && stream.channels > 0 ? stream.channels : 0;
        const act = Array.isArray(list) ? list : [];
        const key = `${n}|${device || ""}|${act.join(",")}`;
        if (key === activeBuilt[dir] || (typeof box.contains === "function" && box.contains(document.activeElement)) ||
            typeof document.createElement !== "function")
            return;
        activeBuilt[dir] = key;
        const items = [];
        for (let c = 1; c <= n; c++) {
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.id = `${dir}-active-${c}`;
            cb.checked = act.includes(c);
            cb.addEventListener("change", () => {
                const chosen = [];
                for (let k = 1; k <= n; k++) if ($(`${dir}-active-${k}`)?.checked) chosen.push(k);
                if (dir === "in" && chosen.length === 0) {  // one input stays active
                    cb.checked = true;
                    return;
                }
                send({type: "active_channels", direction: dir === "in" ? "input" : "output", device: device || "",
                      channels: chosen});
            });
            const lab = document.createElement("label");
            lab.title = `${dir === "in" ? "Input" : "Output"} ${c} active`;
            const key = document.createElement("span");
            key.className = "trace-key-" + ((c - 1) % 4 + 1);  // the colour of its trace
            key.textContent = String(c);
            lab.append(cb, key);
            items.push(lab, " ");
        }
        if (!n) items.push("none open");
        if (typeof box.replaceChildren === "function") box.replaceChildren(...items);
    }
    // The table of active channels by the rule of the kept forms (framework_plan.md, Section 86.14): the browser keeps
    // the gateway's table and sends the one it kept while the gateway holds none (after it started), once a connection.
    const ACTIVE_KEY = "scm-active-channels";
    let activeSent = false;
    function keepActive(m) {
        if (!m || !("active_channels" in m)) return;
        try {
            if (m.active_channels && typeof m.active_channels === "object") {
                localStorage.setItem(ACTIVE_KEY, JSON.stringify(m.active_channels));
            } else if (m.active_channels === null && !activeSent) {
                const kept = localStorage.getItem(ACTIVE_KEY);
                if (kept) {
                    activeSent = true;
                    send({type: "active_channels", table: JSON.parse(kept)});
                }
            }
        } catch (_) { /* no storage, or a copy that does not parse: nothing kept */ }
    }

    // No connection: the lists keep what they showed, but nothing can be chosen until the gateway answers again.
    function lost() {
        activeSent = false;
        for (const dir of ["in", "out"]) {
            activeBuilt[dir] = "";
            for (const cb of $(dir + "-active")?.querySelectorAll?.("input") || []) cb.disabled = true;
        }
        if (!dlg) return;
        for (const id of ["in-device", "in-mode", "in-rate", "in-buffer", "out-device", "out-mode", "out-rate",
                          "out-buffer", "dev-refresh", "in-reopen", "out-reopen", "both-reopen"])
            put($(id), "disabled", true);
    }

    // Whether anything plays: a tone, a source.
    const playing = m => !!m && ((m.tone && m.tone.on) || (m.tones || []).some(t => t && t.on) ||
                                 (m.sources || []).some(s => s.on || s.playing));
    // Back to what is in use, after a question answered No: the lists are not refilled while they have the focus.
    function undoChoice() {
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        if (state) showState(state);
    }

    // What reopening the input restarts on this page (the main page's average and spectrogram, which it registers).
    const inputLosses = () => losses.flatMap(fn => { try { return fn() || []; } catch { return []; } });
    // Whether a request moves the streams onto an ASIO driver or off it, or changes the driver's rate or buffer: both
    // directions then reopen (framework_plan.md, Section 110.19).
    const bothReopen = asio => asio || !!(state && ((state.input && state.input.asio) ||
                                                    (state.output && state.output.asio)));

    // Reopening the input (a new device, mode, rate or buffer) restarts what the page keeps of the input, and a new
    // rate on a card whose output is open in exclusive mode reopens that output too, as does a move onto an ASIO driver
    // or off it, which stops the tone and the sources; the dialog asks first when either applies, naming it
    // (usability review 5.3). The gateway reports "reopening the input" until the engine answers.
    // buffer: ms (frames for the action "asio"); -1 the default; 0 or absent keeps the one asked so far.
    function reopenInput(action, device, rate, from, buffer) {
        const output = state && state.output;
        const card = id => String(id || "").split(",")[0];  // hw:CARD=X of hw:CARD=X,DEV=0
        const linked = rate && device && String(device).startsWith("hw:CARD=") && output &&
            output.share_mode === "exclusive" && card(device) === card(output.device_id);
        const both = bothReopen(action === "asio");
        const lost = inputLosses();
        const warnings = [];
        if (lost.length) warnings.push(`Reopening the input restarts ${lost.join(" and ")}.`);
        if (both && playing(state))
            warnings.push("This reopens the output too, which stops the tone and the signal sources.");
        else if (linked && playing(state))
            warnings.push("Changing the rate on this card stops the tone and the signal sources.");
        if (warnings.length && !confirm(warnings.join(" ") + " Reopen it?")) { undoChoice(); return false; }
        const message = {type: "input", action};
        if (device !== undefined) message.device = device;
        if (rate) message.rate = rate;  // the exclusive-mode rate to ask (Section 17.6)
        if (buffer) message.buffer = buffer;  // Section 110.19
        return send(message, "input", from);
    }
    // A mode chosen: on Windows the device in use, on Linux each mode with a device it takes (Section 27.3).
    function inputMode(action, from) {
        if (!onLinux(state)) return reopenInput(action, undefined, 0, from);
        return reopenInput(action, linuxDevice(state.devices ? state.devices.inputs : [], $("in-device"),
                                               action === "exclusive"), 0, from);
    }
    // The device selected with its mode: on Linux a card with exclusive mode and PipeWire's default with shared mode.
    // An ASIO driver goes with the mode asio, at the input's rate if the driver accepts it, the buffer as asked so far;
    // a Windows device chosen while the lists show ASIO goes with the mode the input used last off the driver.
    function selectedInput() {
        const id = $("in-device").value;
        const list = state && state.devices ? state.devices.inputs : [];
        const d = list.find(x => x.id === id);
        if (isAsio(d)) return {action: "asio", device: id, rate: asioRate(d, state && state.input)};
        if (!onLinux(state)) {
            const shown = $("in-mode").value;
            return {action: shown === "asio" ? lastMode.input || "exclusive" : shown, device: id};
        }
        return {action: cardId(list, id) ? "exclusive" : "default", device: id};
    }
    // The output's device and mode (how: "device", "mode", "rate" or "buffer", the list the user changed): on Linux a
    // card goes in exclusive mode and PipeWire's default in shared mode (interfaces.md, Section 27.3); a rate goes with
    // the device in use in exclusive mode (Section 17.6), or with the driver in use; a buffer with the device and the
    // mode in use (Section 110.19); an ASIO driver chosen with the mode asio.
    function selectedOutput(how) {
        let mode = $("out-mode").value, device = $("out-device").value;
        const list = state && state.devices ? state.devices.outputs : [];
        const out = state && state.output;
        if (how === "rate") {
            if (out && out.asio) return {mode: "asio", device: out.device_id, rate: Number($("out-rate").value)};
            return {mode: "exclusive", device, rate: Number($("out-rate").value)};
        }
        if (how === "buffer" && out)
            return {mode: out.asio ? "asio" : out.share_mode, device: out.device_id,
                    buffer: Number($("out-buffer").value)};
        const d = list.find(x => x.id === device);
        if (how === "device" && isAsio(d)) return {mode: "asio", device, rate: asioRate(d, out)};
        if (mode === "asio") mode = lastMode.output || "exclusive";  // leaving the driver for a Windows device or mode
        if (onLinux(state)) {
            if (how === "device") mode = cardId(list, device) ? "exclusive" : "shared";
            else device = linuxDevice(list, $("out-device"), mode === "exclusive");
        }
        return {mode, device};
    }
    // Reopening the output makes the generator again: a playing tone or source stops, so the dialog asks first; a move
    // onto an ASIO driver or off it, or a change of the driver's rate or buffer, reopens the input too, which restarts
    // what the page keeps of the input.
    function sendOutput(how) {
        const message = Object.assign({type: "output"}, selectedOutput(how));
        const lost = bothReopen(message.mode === "asio") ? inputLosses() : [];
        const warnings = [];
        if (playing(state)) warnings.push("Changing the output stops the tone and the signal sources.");
        if (lost.length) warnings.push(`It reopens the input too, which restarts ${lost.join(" and ")}.`);
        if (warnings.length && !confirm(warnings.join(" ") + " Change it?")) {
            undoChoice();
            return;
        }
        send(message, "output");
    }

    if (dlg) {
        $("in-mode").addEventListener("change", () => inputMode($("in-mode").value, "dialog"));
        // Android: the engine keeps the shared streams' mode, then the shared streams that are open reopen with it
        $("lowlat").addEventListener("change", () => {
            send({type: "latency", low_latency: $("lowlat").checked});
            const shared = s => !!(s && s.share_mode === "shared" && !s.asio);
            if (shared(state && state.input)) inputMode($("in-mode").value, "dialog");
            if (shared(state && state.output)) sendOutput("mode");
        });
        $("in-device").addEventListener("change", () => {
            const s = selectedInput();
            reopenInput(s.action, s.device, s.rate || 0, "dialog");
        });
        $("in-rate").addEventListener("change", () => {
            const s = state && state.input;
            reopenInput(s && s.asio ? "asio" : "exclusive", s && s.device_id ? s.device_id : undefined,
                        Number($("in-rate").value), "dialog");
        });
        // a buffer chosen: the input reopened on the device and in the mode in use, with that buffer
        $("in-buffer").addEventListener("change", () => {
            const s = state && state.input;
            if (!s) return;
            reopenInput(s.asio ? "asio" : inputModeOf(s), s.device_id || undefined, 0, "dialog",
                        Number($("in-buffer").value));
        });
        $("out-mode").addEventListener("change", () => sendOutput("mode"));
        $("out-device").addEventListener("change", () => sendOutput("device"));
        $("out-rate").addEventListener("change", () => sendOutput("rate"));
        $("out-buffer").addEventListener("change", () => sendOutput("buffer"));
        $("in-reopen").addEventListener("click", () => {
            if (state && state.input && !confirm(`Reopen ${state.input.device}?\n\nThe results kept since the device ` +
                "was lost (the scope, the spectrum, the measurements and an FRA run) are replaced by new ones: save " +
                "what you need first.")) return;
            // the device selected, the lost one unless changed
            send(Object.assign({type: "input"}, selectedInput()), "input");
        });
        $("out-reopen").addEventListener("click", () => send(Object.assign({type: "output"}, selectedOutput("device")),
                                                             "output"));
        // Both streams lost (plan Section 61.5): the input's request, then the output's, each with the device and the
        // mode shown, as the two buttons send them (the gateway handles a page's messages in order); on an ASIO driver
        // the input's request reopens both directions, so it goes alone.
        $("both-reopen").addEventListener("click", () => {
            if (state && state.input && state.output && !confirm(`Reopen the input (${state.input.device}) and the ` +
                `output (${state.output.device})?\n\nThe results kept since the devices were lost (the scope, the ` +
                "spectrum, the measurements and an FRA run) are replaced by new ones: save what you need first."))
                return;
            const input = selectedInput();
            send(Object.assign({type: "input"}, input), "input");
            if (input.action !== "asio") send(Object.assign({type: "output"}, selectedOutput("device")), "output");
        });
        $("dev-refresh").addEventListener("click", () => {
            refreshAsked = state && state.devices ? state.devices.refreshes : 0;
            send({type: "devices", action: "refresh"});
        });
    }

    // ---- Shut down --------------------------------------------------------------------------------------------------
    // The engine and the gateway stop, each as on its own Ctrl+C (the gateway's POST /shutdown; interfaces.md,
    // Section 8), after a question, which names a recording that would end. The reply goes on the line under the
    // button; once the gateway has answered, the header says the instrument was shut down and this page no longer
    // connects (the pages' scripts ask ScmHeader.isShutDown before they connect again).
    const shutdownButton = $("shutdown");
    shutdownButton?.addEventListener("click", async () => {
        const recording = (state?.record?.running || []).some(r => r.alive);
        if (!confirm("Shut down the instrument? The engine and the gateway stop, every page loses its connection, " +
                     "and the program has to be started again on its computer." +
                     (recording ? " The recording that is running ends." : ""))) return;
        const line = $("shutdown-msg");
        put(line, "textContent", "Shutting down…");
        put(line, "title", "");
        put(line, "className", "small msg-line");
        try {
            const r = await fetch("/shutdown", {method: "POST", headers: {"Content-Type": "application/json"},
                                                body: "{}"});
            const reply = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(reply.message || `the gateway answered ${r.status}`);
            shutDown = true;
            put(line, "textContent", reply.message || "Shut down.");
            put(line, "title", reply.message || "");
            put(shutdownButton, "disabled", true);
            lost();
            globalThis.ScmHeader?.shutDown?.();
        } catch (e) {
            const text = `Not shut down: ${e.message}`;
            put(line, "textContent", text);
            put(line, "title", text);
            put(line, "className", "small msg-line status-error");
        }
    });

    // ---- presets (framework_plan.md, Sections 86.8 to 86.16; interfaces.md, Section 36) ----------------------------
    // Save writes the current settings into the data folder's presets folder ({type: "preset", action: "save"}); the
    // list holds those and every snapshot's preset (GET /api/presets); Load and From a file open the load window, whose
    // ticked sections go to the gateway ({type: "preset", action: "load"}), which loads them and answers this page
    // with preset_report (header.js passes it here). The report is written in the browser's console too.
    const SECTION_LABELS = {paths: "Paths", audio_interface: "Audio interface", input_controls: "Input controls",
        input_filter: "Input filter", generator: "Generator", scope: "Scope", spectrum: "Spectrum",
        spectrogram: "Spectrogram", measurements: "Measurements", lockin: "Lock-in", meters: "Meters", fra: "FRA",
        sweeps: "Sweeps", impedance: "Impedance"};
    const SECTION_ORDER = Object.keys(SECTION_LABELS);
    let presetItems = [];
    let presetSaving = null;     // the name of the last Save, so that a second Save of it replaces the file
    let presetShown = "";        // the reply last shown, so that a new one refreshes the list
    let loadSource = null;       // what the load window loads: {file} from the list, or {preset} from a file
    let loadKeys = [];           // the sections the load window lists
    const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
    const presetLine = (text, level) => {
        const line = $("pre-reply");
        if (!line) return;
        put(line, "textContent", text);
        put(line, "title", text);
        put(line, "className", "small msg-line" + (level === "error" ? " status-error" : level === "warning" ?
            " status-warning" : ""));
    };

    async function refreshPresets() {
        const list = $("pre-list");
        if (!list || typeof fetch !== "function") return;
        try {
            const r = await fetch("/api/presets", {cache: "no-store"});
            presetItems = r.ok ? ((await r.json()).items || []) : [];
        } catch (_) {
            presetItems = [];
        }
        const keep = list.value;
        list.innerHTML = "";
        for (const it of presetItems) {
            const when = (it.saved_utc || "").replace("T", " ").replace("Z", " UTC");
            const o = new Option((it.source === "snapshot" ? "Snapshot: " : "") + (it.name || it.file) +
                                 (when ? "  ·  " + when : ""), it.file);
            o.title = [it.file, it.note].filter(Boolean).join(" · ");
            list.add(o);
        }
        if (keep && presetItems.some(it => it.file === keep)) list.value = keep;
        presetButtons();
    }
    function presetButtons() {
        const list = $("pre-list");
        const item = presetItems.find(it => it.file === (list ? list.value : ""));
        put($("pre-load"), "disabled", !item);
        put($("pre-delete"), "disabled", !item || item.source !== "preset");  // a snapshot's preset goes with it
    }

    // The gateway's reply to this page's Save, Delete or Load: on the line under the buttons; a new one refreshes the
    // list, which a Save or a Delete changed.
    function showPresets(m) {
        const p = m && m.presets;
        if (!p) return;
        const text = mine(m, "presets.message") ? (p.message || "") : "";
        if (text !== presetShown) {
            presetShown = text;
            presetLine(text, p.level);
            if (/^(Saved|Deleted)/.test(text)) refreshPresets();
            // a load refused before it started sends no report: its reason shows in the load window, whose Load is on
            // again
            if (/^(Not loaded|A preset is loading)/.test(text) && $("pre-load-dialog")?.open) {
                put($("pre-load-line"), "textContent", text);
                put($("pre-go"), "disabled", false);
            }
            // the step under way while the load runs ("Loading NAME: Audio interface…")
            if (p.loading && /^Loading /.test(text) && $("pre-load-dialog")?.open)
                put($("pre-load-line"), "textContent", text);
        }
    }

    const sectionSummary = (key, s) => {
        if (key === "lockin" && Array.isArray(s.demods)) {
            const on = s.demods.filter(d => d && d.on).length;
            return `${on} demodulator${on === 1 ? "" : "s"} on`;
        }
        if (key === "generator" && s.signals && typeof s.signals === "object") {
            const all = Object.values(s.signals), on = all.filter(x => x && x.on).length;
            return `${all.length} row${all.length === 1 ? "" : "s"}, ${on} on`;
        }
        if (key === "audio_interface") return [s.input && s.input.name, s.output && s.output.name].filter(Boolean)
            .join(", ");
        if (key === "meters" && Array.isArray(s.panels)) return `${s.panels.length} panels`;
        return "";
    };

    // The load window for a preset: its name, note, time and program, then one ticked box per section it holds, and
    // under the Generator's "Start the outputs as saved", ticked.
    function openLoad(p, source) {
        const box = $("pre-sections"), w = $("pre-load-dialog");
        if (!box || !w) return;
        loadSource = source;
        const about = [p.name, p.note, p.saved_utc && "saved " + p.saved_utc, p.program && "by " + p.program]
            .filter(Boolean).join(" · ");
        put($("pre-load-about"), "textContent", about);
        // a key this program does not know is listed too, by its own name, and the gateway reports it skipped; a key no
        // element id can take is left out of the window
        const keys = Object.keys(p.sections && typeof p.sections === "object" ? p.sections : {})
            .filter(k => /^\w+$/.test(k)).sort((a, b) =>
                (SECTION_ORDER.indexOf(a) + 1 || 99) - (SECTION_ORDER.indexOf(b) + 1 || 99));
        loadKeys = keys;
        box.innerHTML = "";
        for (const k of keys) {
            const id = "pre-sec-" + k;
            const sum = sectionSummary(k, p.sections[k] || {});
            box.insertAdjacentHTML("beforeend", `<label for="${id}">${SECTION_LABELS[k] || k}</label>` +
                `<span><input type="checkbox" id="${id}" checked>` +
                (sum ? ` <span class="small">${esc(sum)}</span>` : "") + "</span>");
            if (k === "generator")
                box.insertAdjacentHTML("beforeend", '<span></span><span><label><input type="checkbox" ' +
                    'id="pre-start" checked> Start the outputs as saved</label></span>');
        }
        $("pre-sec-generator")?.addEventListener("change", () => {
            put($("pre-start"), "disabled", !$("pre-sec-generator").checked);
        });
        put($("pre-load-line"), "textContent", keys.length ? "" : "This preset holds no section.");
        put($("pre-go"), "disabled", !keys.length);
        if (!w.open) w.show();
    }

    $("pre-list")?.addEventListener("change", presetButtons);
    $("pre-save")?.addEventListener("click", () => {
        const name = $("pre-name").value.trim();
        const replace = presetSaving === name && /exists/.test(presetShown);
        presetSaving = name;
        send({type: "preset", action: "save", name, note: $("pre-note").value, replace});
    });
    $("pre-load")?.addEventListener("click", async () => {
        const file = $("pre-list").value;
        try {
            const r = await fetch("/api/preset/file/" + file.split("/").map(encodeURIComponent).join("/"),
                                  {cache: "no-store"});
            if (!r.ok) throw new Error(await r.text());
            openLoad(await r.json(), {file});
        } catch (e) {
            presetLine(`Not opened: ${e.message}`, "error");
        }
    });
    $("pre-file-open")?.addEventListener("click", () => $("pre-file").click());
    $("pre-file")?.addEventListener("change", () => {
        const f = $("pre-file").files && $("pre-file").files[0];
        if (!f) return;
        f.text().then(text => {
            const p = JSON.parse(text);
            if (!p || p.format !== "soundcard-preset") throw new Error("the file is not a preset");
            openLoad(p, {preset: p});
        }).catch(e => presetLine(`Not opened: ${e.message}`, "error")).finally(() => { $("pre-file").value = ""; });
    });
    $("pre-delete")?.addEventListener("click", () => {
        const file = $("pre-list").value;
        if (!file || !confirm(`Delete ${file} from the data folder? It cannot be undone.`)) return;
        send({type: "preset", action: "delete", file});
    });
    $("pre-go")?.addEventListener("click", () => {
        if (!loadSource) return;
        const sections = loadKeys.filter(k => $("pre-sec-" + k)?.checked);
        if (!sections.length) {
            put($("pre-load-line"), "textContent", "Tick at least one section.");
            return;
        }
        const start = $("pre-start") ? $("pre-start").checked : true;
        if (send(Object.assign({type: "preset", action: "load", sections, start_outputs: start}, loadSource))) {
            put($("pre-load-line"), "textContent", "Loading…");
            put($("pre-go"), "disabled", true);
        }
    });
    $("pre-load-close")?.addEventListener("click", () => $("pre-load-dialog").close());
    $("pre-report-close")?.addEventListener("click", () => $("pre-report").close());
    document.addEventListener?.("keydown", e => {
        if (e.key !== "Escape" || e.defaultPrevented) return;
        for (const id of ["pre-load-dialog", "pre-report"]) if ($(id)?.open) $(id).close();
    });
    $("hdr-settings-open")?.addEventListener("click", () => { if ($("hdr-settings")?.open) refreshPresets(); });

    // The gateway's report of a load this page asked for: in the browser's console, and in the report window, each
    // section's lines together, the skipped ones in the caution colour.
    function presetReport(m) {
        const lines = Array.isArray(m.lines) ? m.lines : [];
        for (const l of lines) console.log(`preset "${m.name}": ${l.kind}: ${l.text}`);
        put($("pre-load-line"), "textContent", "");
        put($("pre-go"), "disabled", false);
        $("pre-load-dialog")?.open && $("pre-load-dialog").close();
        const list = $("pre-report-list"), w = $("pre-report");
        if (!list || !w) return;
        put($("pre-report-title"), "textContent", `Loaded ${m.name}` + (m.skipped ? `: ${m.skipped} skipped` : ""));
        list.innerHTML = lines.map(l => `<p class="${l.kind === "skipped" ? "status-warning" : ""}">` +
            `${l.kind === "skipped" ? "Skipped: " : l.kind === "note" ? "Note: " : ""}${esc(l.text)}</p>`).join("") ||
            "<p>Nothing was loaded.</p>";
        if (!w.open) w.show();
    }

    globalThis.ScmSettings = {
        // header.js: the page's connection, as {send(message): bool, mine(state, path): bool}
        link(l) { link = l; },
        // header.js: every state message
        state(m) {
            state = m;
            keepActive(m);
            if (!shutDown) showState(m);
            showPresets(m);
        },
        // header.js: a preset's load report to this page (Section 86.13)
        presetReport,
        // header.js: the connection closed
        lost,
        // a page: fn() lists what reopening the input restarts there ("the average of 12 FFT frames")
        inputLosses(fn) { losses.push(fn); },
        // a page's own panel reopens the input with a mode (the main page's Use Shared, raw and Use Exclusive): asked
        // and sent as the dialog does, its reply then shown under that panel
        inputMode: action => inputMode(action, "page"),
        // a page's own panel sent a request about a direction itself (the enhancements' switch): its reply shows there
        sent(direction) { sender[direction] = "page"; },
        // who sent the last request about a direction: "dialog", "page" or null
        from: direction => sender[direction],
        replyKind,
        rateLabel,
        // the active inputs, from 1, of an input stream of n channels (framework_plan.md, Section 145.12): the last
        // state's list for the device open, or every channel before a state holds one
        activeInputs(n) {
            const a = state && state.active && Array.isArray(state.active.inputs) ? state.active.inputs : null;
            const all = Array.from({length: Math.max(0, n | 0)}, (_, i) => i + 1);
            return a ? all.filter(c => a.includes(c)) : all;
        },
    };
})();
