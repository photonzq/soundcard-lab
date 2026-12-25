"""The spectrogram's row limit and combining as user settings (framework_plan.md, Section 156.7, the user's choices):
the gateway's limit of 100 rows a second becomes `max_rows`, one of 100, 50, 25, 10 and 5, and `combine` sets how a row
combines the segments it takes, their power's mean (`mean`, as before) or each bin's largest power (`peak`). Applied to
the working files of the repository (each file's line endings kept): the gateway's spectrogram (processing.h/.cpp), its
message and state (main_page.cpp, state_defaults.inc), presets (preset.cpp), the gateway checks and their reference
data (main_check.cpp, preset_check.cpp, data/main_gateway.json), the Python reference (scm_client/processing.py), the
main page (index.html, fftdialog.js, app.js), its check (page_logic_check.js) and the interface notes (interfaces.md,
preset_file_format.md). Each replacement must find its text exactly once, or nothing is written.

    python edit_row_limit.py REPO_ROOT
"""
import re
import sys
from pathlib import Path

EDITS = {}


def edit(path, old, new):
    EDITS.setdefault(path, []).append((old, new))


# ---- the gateway's spectrogram ------------------------------------------------------------------------------------------
H = "gateway/src/processing.h"
edit(H, r"""// Rows of the short-time power spectrum of one channel, in dBFS, for the spectrogram: one windowed FFT segment of
// nfft samples every hop = nfft (1 - overlap) samples, with the conventions of Spectrum. When segments come faster
// than kSgramMaxRowsPerS, consecutive segments are averaged (power) into one row. At a break the partial segment and
// the partial average are dropped, and the next row is flagged as following a break.
constexpr int kSgramMaxRowsPerS = 100;""",
     r"""// Rows of the short-time power spectrum of one channel, in dBFS, for the spectrogram: one windowed FFT segment of
// nfft samples every hop = nfft (1 - overlap) samples, with the conventions of Spectrum. When segments come faster
// than max_rows a second, consecutive segments are combined into one row: the mean of their power, or with peak each
// bin's largest power (framework_plan.md, Section 156.7). At a break the partial segment and the partial row are
// dropped, and the next row is flagged as following a break.
constexpr int kSgramMaxRowsPerS = 100;   // the default limit
extern const uint32_t kSgramMaxRows[5];  // 100, 50, 25, 10, 5: the limits offered, rows a second""")
edit(H, r"""    uint32_t average;
    std::vector<double> seg;""",
     r"""    uint32_t average;   // segments in a row
    uint32_t max_rows;  // rows a second at most, one of kSgramMaxRows
    bool peak;          // a row is each bin's largest power over its segments, not their mean
    std::vector<double> seg;""")
edit(H, r"""// NaN leaves nfft, overlap or channel as they are, a null or unknown window name the window.
void spectrogram_configure(Spectrogram* g, double nfft, const char* window, double overlap, double channel);""",
     r"""// NaN leaves nfft, overlap, channel or max_rows as they are (max_rows also when it is not one of kSgramMaxRows), a
// null or unknown window name the window, and a null combine or one other than "mean" and "peak" the combining.
void spectrogram_configure(Spectrogram* g, double nfft, const char* window, double overlap, double channel,
                           double max_rows, const char* combine);""")

C = "gateway/src/processing.cpp"
edit(C, r"""const double kSgramOverlaps[4] = {0.0, 0.5, 0.75, 0.875};""",
     r"""const double kSgramOverlaps[4] = {0.0, 0.5, 0.75, 0.875};
const uint32_t kSgramMaxRows[5] = {100, 50, 25, 10, 5};""")
edit(C, r"""std::ceil(g->rate / g->hop / kSgramMaxRowsPerS)""", r"""std::ceil(g->rate / g->hop / g->max_rows)""")
edit(C, r"""    // A^2/2 after the coherent-gain correction. Average that linear power before converting to dBFS.""",
     r"""    // A^2/2 after the coherent-gain correction. Combine that linear power (the mean, or with peak each bin's largest)
    // before converting to dBFS.""")
edit(C, r"""        g->acc[k] += p;
    }
    g->acc_n += 1;""",
     r"""        if (!g->peak) g->acc[k] += p;
        else if (p > g->acc[k]) g->acc[k] = p;
    }
    g->acc_n += 1;""")
edit(C, r"""        for (uint32_t k = 0; k < B; ++k)
            g->rows[at + k] = static_cast<float>(10.0 * std::log10(std::max(g->acc[k] / g->average, 0.5e-30) / 0.5));""",
     r"""        for (uint32_t k = 0; k < B; ++k) {
            const double p = g->peak ? g->acc[k] : g->acc[k] / g->average;
            g->rows[at + k] = static_cast<float>(10.0 * std::log10(std::max(p, 0.5e-30) / 0.5));
        }""")
edit(C, r"""    g->channel = 0;
    sgram_setup(g);
}""",
     r"""    g->channel = 0;
    g->max_rows = kSgramMaxRowsPerS;
    g->peak = false;
    sgram_setup(g);
}""")
edit(C, r"""void spectrogram_configure(Spectrogram* g, double nfft, const char* window, double overlap, double channel) {
    uint32_t n_nfft = g->nfft, n_ch = g->channel;
    int n_win = g->window_kind;
    double n_ov = g->overlap;""",
     r"""void spectrogram_configure(Spectrogram* g, double nfft, const char* window, double overlap, double channel,
                           double max_rows, const char* combine) {
    uint32_t n_nfft = g->nfft, n_ch = g->channel, n_max = g->max_rows;
    int n_win = g->window_kind;
    double n_ov = g->overlap;
    bool n_peak = g->peak;
    if (!std::isnan(max_rows))
        for (uint32_t r : kSgramMaxRows)
            if (max_rows == r) n_max = r;
    if (combine != nullptr) {
        if (std::strcmp(combine, "mean") == 0) n_peak = false;
        if (std::strcmp(combine, "peak") == 0) n_peak = true;
    }""")
edit(C, r"""    if (n_nfft != g->nfft || n_win != g->window_kind || n_ov != g->overlap || n_ch != g->channel) {
        g->nfft = n_nfft;
        g->window_kind = n_win;
        g->overlap = n_ov;
        g->channel = n_ch;
        sgram_setup(g);""",
     r"""    if (n_nfft != g->nfft || n_win != g->window_kind || n_ov != g->overlap || n_ch != g->channel ||
        n_max != g->max_rows || n_peak != g->peak) {
        g->nfft = n_nfft;
        g->window_kind = n_win;
        g->overlap = n_ov;
        g->channel = n_ch;
        g->max_rows = n_max;
        g->peak = n_peak;
        sgram_setup(g);""")

M = "gateway/src/main_page.cpp"
edit(M, r"""    const std::string win = jstr(c, "window", "hann");
    spectrogram_configure(&g_sgram, jnum(c, "nfft", 2048), win.c_str(), jnum(c, "overlap", 0.75), jnum(c, "channel", 0));
    yyjson_mut_doc* d = SD();
    jset_int(d, c, "nfft", g_sgram.nfft);
    jset_str(d, c, "window", kWindowNames[g_sgram.window_kind]);
    jset_num(d, c, "overlap", g_sgram.overlap);
    jset_int(d, c, "channel", g_sgram.channel);""",
     r"""    const std::string win = jstr(c, "window", "hann"), combine = jstr(c, "combine", "mean");
    spectrogram_configure(&g_sgram, jnum(c, "nfft", 2048), win.c_str(), jnum(c, "overlap", 0.75), jnum(c, "channel", 0),
                          jnum(c, "max_rows", kSgramMaxRowsPerS), combine.c_str());
    yyjson_mut_doc* d = SD();
    jset_int(d, c, "nfft", g_sgram.nfft);
    jset_str(d, c, "window", kWindowNames[g_sgram.window_kind]);
    jset_num(d, c, "overlap", g_sgram.overlap);
    jset_int(d, c, "channel", g_sgram.channel);
    jset_int(d, c, "max_rows", g_sgram.max_rows);
    jset_str(d, c, "combine", g_sgram.peak ? "peak" : "mean");""")
edit(M, r"""        if (!std::isnan(o)) jset_num(d, c, "overlap", o);
    }
    if (g_have_sgram) configure_spectrogram();""",
     r"""        if (!std::isnan(o)) jset_num(d, c, "overlap", o);
    }
    // the row limit and how a row combines its segments (framework_plan.md, Section 156.7): only the values offered
    if (m_int(m, "max_rows", &v))
        for (uint32_t r : kSgramMaxRows)
            if (v == r) jset_int(d, c, "max_rows", v);
    static const char* const kCombine[] = {"mean", "peak"};
    if (mstr_in(m, "combine", kCombine, 2)) jset_str(d, c, "combine", mstr(m, "combine", ""));
    if (g_have_sgram) configure_spectrogram();""")

edit("gateway/src/state_defaults.inc",
     'R"json("spectrogram":{"channel":0,"nfft":2048,"overlap":0.75,"window":"hann"},)json"',
     'R"json("spectrogram":{)json"\n'
     '        R"json("channel":0,"combine":"mean","max_rows":100,"nfft":2048,"overlap":0.75,"window":"hann")json"\n'
     '      R"json(},)json"')

P = "gateway/src/preset.cpp"
edit(P, r"""    keys(d, s, sg, {"nfft", "window", "overlap"});""",
     r"""    keys(d, s, sg, {"nfft", "window", "overlap", "max_rows", "combine"});""")
edit(P, r"""        unknown("spectrogram", x, {"nfft", "window", "overlap", "channel"});
        Out o("spectrogram");
        keys(o.d, o.o, x, {"nfft", "window", "overlap"});""",
     r"""        unknown("spectrogram", x, {"nfft", "window", "overlap", "channel", "max_rows", "combine"});
        Out o("spectrogram");
        keys(o.d, o.o, x, {"nfft", "window", "overlap", "max_rows", "combine"});""")

# ---- the gateway checks ---------------------------------------------------------------------------------------------------
MC = "gateway/checks/main_check.cpp"
edit(MC, r"""        spectrogram_configure(&g, D(cfg, "nfft"), win.c_str(), D(cfg, "overlap"), D(cfg, "channel"));""",
     r"""        spectrogram_configure(&g, D(cfg, "nfft"), win.c_str(), D(cfg, "overlap"), D(cfg, "channel"), kNaN, nullptr);""")
edit(MC, r"""int main() {
    gw_init(30.0);""",
     r"""// The spectrogram's row limit and combining (framework_plan.md, Section 156.7). With 2048 points and 75 % overlap at
// 48 kHz the segments come 93.75 times a second, under the default limit of 100, so that each row is one segment's
// power; at a limit of 25 the gateway combines ceil(93.75 / 25) = 4 segments into a row. Fed the same samples, each
// limited row is 10 log10 of the mean of the four unlimited rows' powers (combine "mean") or of the largest of them
// (combine "peak"), the rows a quarter as many and four times as far apart. A limit or a combining outside the lists
// leaves the settings as they were.
static void check_sgram_row_limit() {
    const double fs = 48000.0, pi = std::acos(-1.0);
    const uint32_t frames = 48000, C = 2;
    std::vector<float> data(static_cast<size_t>(frames) * C);
    uint32_t s = 12345u;
    for (uint32_t i = 0; i < frames; ++i) {
        s = s * 1664525u + 1013904223u;  // a linear congruential generator (Numerical Recipes, 2nd ed., Eq. 7.1.6)
        const double u = static_cast<double>(s >> 8) / 16777216.0 - 0.5, t = i / fs;
        // a 1 kHz tone whose level swings at 3 Hz, a burst of 5 kHz for 5 ms at 0.5 s, and noise
        double x = 0.25 * std::sin(2.0 * pi * 1000.0 * t) * (1.0 + 0.5 * std::sin(2.0 * pi * 3.0 * t)) + 0.01 * u;
        if (t >= 0.5 && t < 0.505) x += 0.5 * std::sin(2.0 * pi * 5000.0 * t);
        data[static_cast<size_t>(i) * C] = static_cast<float>(x);
        data[static_cast<size_t>(i) * C + 1] = 0.0f;
    }
    const DataPiece piece{0, frames, true};
    auto rows_of = [&](double max_rows, const char* combine, Spectrogram* g, std::vector<float>* rows) {
        spectrogram_init(g, fs, C);
        spectrogram_configure(g, 2048, "hann", 0.75, 0, max_rows, combine);
        spectrogram_feed(g, 0, data.data(), &piece, 1);
        std::vector<uint8_t> flags;
        double t0 = 0;
        if (!spectrogram_take(g, rows, &flags, &t0)) rows->clear();
    };
    Spectrogram a, b;
    std::vector<float> ra, rb;
    rows_of(kNaN, nullptr, &a, &ra);
    const uint32_t B = spectrogram_bins(&a);
    const size_t na = ra.size() / B;
    check_int("row limit: 100 a second by default, one segment a row at 93.75 segments a second", a.average, 1);
    for (const char* combine : {"mean", "peak"}) {
        const bool peak = std::strcmp(combine, "peak") == 0;
        rows_of(25, combine, &b, &rb);
        const std::string nm = std::string("row limit 25, ") + combine;
        check_int(nm + ": segments in a row", b.average, 4);
        check_num(nm + ": row interval (s)", spectrogram_row_interval(&b), 4.0 * 512.0 / fs, 1e-15);
        const size_t nb = rb.size() / B;
        check_int(nm + ": rows, a quarter of the unlimited rows", static_cast<int64_t>(nb),
                  static_cast<int64_t>(na / 4));
        double worst = 0.0;
        for (size_t j = 0; j < nb; ++j)
            for (uint32_t k = 0; k < B; ++k) {
                double sum = 0.0, top = 0.0;
                for (size_t q = 0; q < 4; ++q) {
                    const double p = std::pow(10.0, ra[(4 * j + q) * B + k] / 10.0);
                    sum += p;
                    top = std::max(top, p);
                }
                const double ref = 10.0 * std::log10(peak ? top : sum / 4.0);
                worst = std::max(worst, std::fabs(rb[j * B + k] - ref));
            }
        // the unlimited rows are float32 dBFS, rounded by up to 8e-6 dB at 100 dB, and the limited rows again
        check_num(nm + ": every bin of every row against the four unlimited rows' " +
                      (peak ? "largest power" : "mean power") + " (largest difference, dB)",
                  worst, 0.0, 2e-5);
        spectrogram_free(&b);
    }
    spectrogram_configure(&a, kNaN, nullptr, kNaN, kNaN, 37, "median");
    check_str("row limit 37 and combine median: the settings as they were",
              std::to_string(a.max_rows) + (a.peak ? " peak" : " mean"), "100 mean");
    spectrogram_free(&a);
}

int main() {
    gw_init(30.0);""")
edit(MC, r"""    check_processing();
    check_measure();""",
     r"""    check_processing();
    check_sgram_row_limit();
    check_measure();""")

PC = "gateway/checks/preset_check.cpp"
edit(PC, r"""// A generator row's outputs (framework_plan.md, Section 119):""",
     r"""// The spectrogram's row limit and combining (framework_plan.md, Section 156.7): a message sets them, values outside the
// lists are left out, and a preset saves them and loads them back.
void check_sgram_row_limit() {
    std::printf("the spectrogram's row limit and combining (plan Section 156.7)\n");
    gw_set_command_hook(stand_in);
    set_streams(48000);
    const auto both = [] { return field("/spectrogram/max_rows") + " " + field("/spectrogram/combine"); };
    check_text("the defaults: at most 100 rows a second, the power mean", both(), "100 \"mean\"");
    send(R"({"type":"spectrogram","max_rows":25,"combine":"peak"})");
    check_text("max_rows 25 and combine peak: taken", both(), "25 \"peak\"");
    send(R"({"type":"spectrogram","max_rows":37,"combine":"median"})");
    check_text("max_rows 37 and combine median: left out, the settings as they were", both(), "25 \"peak\"");
    const std::string text = preset_text("rows", "");
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    check_text("  a preset saves them in its spectrogram section",
               jfield(r, "/sections/spectrogram/max_rows") + " " + jfield(r, "/sections/spectrogram/combine"),
               "25 \"peak\"");
    if (d) yyjson_doc_free(d);
    send(R"({"type":"spectrogram","max_rows":100,"combine":"mean"})");
    load_text(text, {"spectrogram"});
    check_text("  and loads them back", both(), "25 \"peak\"");
    send(R"({"type":"spectrogram","max_rows":100,"combine":"mean"})");
}

// A generator row's outputs (framework_plan.md, Section 119):""")
edit(PC, r"""    check_overlap_limit();
    check_tables();""",
     r"""    check_overlap_limit();
    check_sgram_row_limit();
    check_tables();""")

# ---- the Python reference ---------------------------------------------------------------------------------------------
PY = "frontend/scm_client/processing.py"
edit(PY, r"""    nfft samples every hop = nfft (1 - overlap) samples, with the conventions of Spectrum. When segments come faster
    than MAX_ROWS_PER_S, consecutive segments are averaged (power) into one row. At a break the partial segment and the
    partial average are dropped, and the next row is flagged as following a break.""",
     r"""    nfft samples every hop = nfft (1 - overlap) samples, with the conventions of Spectrum. When segments come faster
    than max_rows a second (MAX_ROWS_PER_S by default, one of MAX_ROWS), consecutive segments are combined into one row:
    the mean of their power, or with combine "peak" each bin's largest power (framework_plan.md, Section 156.7). At a
    break the partial segment and the partial row are dropped, and the next row is flagged as following a break.""")
edit(PY, r"""    MAX_ROWS_PER_S = 100
    OVERLAPS = (0.0, 0.5, 0.75, 0.875)""",
     r"""    MAX_ROWS_PER_S = 100
    MAX_ROWS = (100, 50, 25, 10, 5)
    OVERLAPS = (0.0, 0.5, 0.75, 0.875)""")
edit(PY, r"""        self.nfft, self.window_kind, self.overlap, self.channel = 2048, "hann", 0.75, 0
        self._setup()

    def configure(self, nfft=None, window_kind=None, overlap=None, channel=None):
        new = [self.nfft, self.window_kind, self.overlap, self.channel]""",
     r"""        self.nfft, self.window_kind, self.overlap, self.channel = 2048, "hann", 0.75, 0
        self.max_rows, self.combine = self.MAX_ROWS_PER_S, "mean"
        self._setup()

    def configure(self, nfft=None, window_kind=None, overlap=None, channel=None, max_rows=None, combine=None):
        new = [self.nfft, self.window_kind, self.overlap, self.channel, self.max_rows, self.combine]""")
edit(PY, r"""            new[3] = int(min(max(int(channel), 0), self.channels - 1))
        if new != [self.nfft, self.window_kind, self.overlap, self.channel]:
            self.nfft, self.window_kind, self.overlap, self.channel = new
            self._setup()""",
     r"""            new[3] = int(min(max(int(channel), 0), self.channels - 1))
        if max_rows is not None and max_rows in self.MAX_ROWS:
            new[4] = int(max_rows)
        if combine in ("mean", "peak"):
            new[5] = combine
        if new != [self.nfft, self.window_kind, self.overlap, self.channel, self.max_rows, self.combine]:
            self.nfft, self.window_kind, self.overlap, self.channel, self.max_rows, self.combine = new
            self._setup()""")
edit(PY, r"""np.ceil(self.rate / self.hop / self.MAX_ROWS_PER_S)""", r"""np.ceil(self.rate / self.hop / self.max_rows)""")
edit(PY, r"""        self.acc += p
        self.acc_n += 1
        if self.acc_n == self.average:
            row = 10.0 * np.log10(np.maximum(self.acc / self.average, 0.5e-30) / 0.5)""",
     r"""        if self.combine == "peak":
            np.maximum(self.acc, p, out=self.acc)
        else:
            self.acc += p
        self.acc_n += 1
        if self.acc_n == self.average:
            combined = self.acc if self.combine == "peak" else self.acc / self.average
            row = 10.0 * np.log10(np.maximum(combined, 0.5e-30) / 0.5)""")

# ---- the main page ----------------------------------------------------------------------------------------------------------
HTML = "frontend/web/index.html"
edit(HTML, r"""                    <option value="rect">Rectangular</option>
                </select>
                <label for="sg-overlap">Overlap</label>""",
     r"""                    <option value="rect">Rectangular</option>
                </select>
                <select id="sg-maxrows" hidden>
                    <option value="100" selected>100</option>
                    <option value="50">50</option>
                    <option value="25">25</option>
                    <option value="10">10</option>
                    <option value="5">5</option>
                </select>
                <select id="sg-combine" hidden>
                    <option value="mean" selected>Power mean</option>
                    <option value="peak">Peak hold</option>
                </select>
                <label for="sg-overlap">Overlap</label>""")
edit(HTML, r"""    <div class="form">
        <label for="fft-window">Window</label>
        <select id="fft-window"></select>
    </div>""",
     r"""    <div class="form">
        <label for="fft-window">Window</label>
        <select id="fft-window"></select>
        <label for="fft-maxrows" id="fft-maxrows-l" hidden>Rows a second, at most</label>
        <select id="fft-maxrows" hidden></select>
        <label for="fft-combine" id="fft-combine-l" hidden>Combined by</label>
        <select id="fft-combine" hidden></select>
    </div>""")
edit(HTML, r""" A click on a row applies its length; the dialog stays open.</span></h2>""",
     r""" For the spectrogram, Rows a second, at most, is the most rows the gateway sends in a second: when the FFTs come faster, it combines k of them into each row, k the smallest whole number that keeps the rows within the limit, as Combined by says. Power mean averages their power, which steadies the floor, while an event within one of the k FFTs reads 10 log<sub>10</sub> k dB lower; Peak hold takes each bin's largest power, which keeps such an event at its level and reads the floor higher. New row every then gives k h / f<sub>s</sub>. A click on a row applies its length; the dialog stays open.</span></h2>""")

FD = "frontend/web/fftdialog.js"
edit(FD, r"""// lengths can be compared.
"use strict";""",
     r"""// lengths can be compared. For the spectrogram the dialog also sets the gateway's row limit and how a row combines
// several FFTs (framework_plan.md, Section 156.7), two more hidden lists of the page.
"use strict";""")
edit(FD, r"""        // the window list: the target's own choices, its value kept
        const wsel = $("fft-window");
        if (wsel.dataset.of !== cfg.window.id) {
            wsel.innerHTML = Array.from(cfg.window.options || []).map(o =>
                `<option value="${o.value}">${o.text || o.textContent || o.value}</option>`).join("");
            wsel.dataset.of = cfg.window.id;
        }
        wsel.value = win;
        $("fft-basis").textContent = rate > 0
            ? `At ${rate} Hz (${cfg.source}); ${optionText(cfg.window, win)}, ENBW ${enbwBins(win).toFixed(2)} bins; ` +
              `overlap ${+(overlap * 100).toFixed(1)} %${cfg.overlapFixed ? " (fixed)" : ""}.`""",
     r"""        // the window list: the target's own choices, its value kept
        mirror(cfg.window, $("fft-window"));
        // the spectrogram's row limit and how several FFTs make one row, for a target that has them: the gateway
        // combines ceil(fs / hop / limit) FFTs into a row when they come faster than the limit (processing.cpp)
        const rowsOn = !!(cfg.maxRows && cfg.combine);
        for (const id of ["fft-maxrows-l", "fft-maxrows", "fft-combine-l", "fft-combine"])
            if ($(id)) $(id).hidden = !rowsOn;
        if (rowsOn) {
            mirror(cfg.maxRows, $("fft-maxrows"));
            mirror(cfg.combine, $("fft-combine"));
        }
        const limit = rowsOn ? parseInt(cfg.maxRows.value, 10) || 0 : 0;
        const rowsText = rowsOn
            ? `; at most ${limit} rows a second, ${optionText(cfg.combine, cfg.combine.value).toLowerCase()}` : "";
        $("fft-basis").textContent = rate > 0
            ? `At ${rate} Hz (${cfg.source}); ${optionText(cfg.window, win)}, ENBW ${enbwBins(win).toFixed(2)} bins; ` +
              `overlap ${+(overlap * 100).toFixed(1)} %${cfg.overlapFixed ? " (fixed)" : ""}${rowsText}.`""")
edit(FD, r"""            const hop = Math.max(1, Math.round(n * (1 - overlap)));""",
     r"""            const hop = Math.max(1, Math.round(n * (1 - overlap)));
            const k = limit > 0 && rate > 0 ? Math.max(1, Math.ceil(rate / hop / limit)) : 1;  // FFTs in a row""")
edit(FD, r"""                `<td class="num">${fmtTime(rate > 0 ? hop / rate : 0)}</td></tr>`;""",
     r"""                `<td class="num">${fmtTime(rate > 0 ? k * hop / rate : 0)}</td></tr>`;""")
edit(FD, r"""    function apply(sel, value) {""",
     r"""    // A list of the dialog that shows one of the target's hidden lists: its options copied once, its value kept.
    function mirror(src, sel) {
        if (!sel) return;
        if (sel.dataset.of !== src.id) {
            sel.innerHTML = Array.from(src.options || []).map(o =>
                `<option value="${o.value}">${o.text || o.textContent || o.value}</option>`).join("");
            sel.dataset.of = src.id;
        }
        sel.value = src.value;
    }

    function apply(sel, value) {""")
edit(FD, r"""    // <select> elements), changed (sel) (sends the settings), rate () (Hz, 0 while unknown), overlap () (fraction),
    // overlapFixed, source ("input" or "output"), frameWord ("frame" or "row"), place}.""",
     r"""    // <select> elements), changed (sel) (sends the settings), rate () (Hz, 0 while unknown), overlap () (fraction),
    // overlapFixed, source ("input" or "output"), frameWord ("frame" or "row"), place, and for the spectrogram maxRows
    // and combine (two more hidden lists)}.""")
edit(FD, r"""        $("fft-close").addEventListener("click", () => $("fft-dialog").close());""",
     r"""        for (const [id, key] of [["fft-maxrows", "maxRows"], ["fft-combine", "combine"]]) {
            if (!$(id)) continue;
            $(id).addEventListener("change", () => {
                if (!cfg || !cfg[key]) return;
                apply(cfg[key], $(id).value);
                render();
            });
        }
        $("fft-close").addEventListener("click", () => $("fft-dialog").close());""")

APP = "frontend/web/app.js"
edit(APP, r"""                  ids: ["sg-nfft-pick", "sg-window-pick", "sg-res"]},""",
     r"""                  ids: ["sg-nfft-pick", "sg-window-pick", "sg-res"],
                  maxRows: $("sg-maxrows"), combine: $("sg-combine")},  // framework_plan.md, Section 156.7""")
edit(APP, r"""          overlap: parseFloat($("sg-overlap").value),
          channel: listChannel(""",
     r"""          overlap: parseFloat($("sg-overlap").value),
          max_rows: parseInt($("sg-maxrows").value, 10), combine: $("sg-combine").value,
          channel: listChannel(""")
edit(APP, r"""    if (sg) { follow("sg-nfft", String(sg.nfft)); follow("sg-window", sg.window); follow("sg-overlap", String(sg.overlap)); }""",
     r"""    if (sg) {
        follow("sg-nfft", String(sg.nfft)); follow("sg-window", sg.window); follow("sg-overlap", String(sg.overlap));
        if (sg.max_rows !== undefined) follow("sg-maxrows", String(sg.max_rows));
        if (sg.combine) follow("sg-combine", sg.combine);
    }""")
edit(APP, r"""        $("sg-overlap").value = String(m.spectrogram.overlap);
        synced = true;""",
     r"""        $("sg-overlap").value = String(m.spectrogram.overlap);
        if (m.spectrogram.max_rows !== undefined) $("sg-maxrows").value = String(m.spectrogram.max_rows);
        if (m.spectrogram.combine) $("sg-combine").value = m.spectrogram.combine;
        synced = true;""")

PLC = "frontend/checks/page_logic_check.js"
edit(PLC, r"""    check("the length button opens the dialog (1 = yes)", elements["fft-dialog"].open ? 1 : 0, 1, 0);""",
     r"""    check("the length button opens the dialog (1 = yes)", elements["fft-dialog"].open ? 1 : 0, 1, 0);
    check("the spectrum's dialog hides the spectrogram's row limit and combining (1 = yes)",
          elements["fft-maxrows"].hidden && elements["fft-combine"].hidden ? 1 : 0, 1, 0);""")
edit(PLC, r"""    check(`the spectrogram's basis line: overlap 75 % ("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.endsWith("overlap 75 %.") ? 1 : 0, 1, 0);""",
     r"""    check(`the spectrogram's basis line: overlap 75 %, at most 100 rows a second, power mean ` +
          `("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.endsWith("overlap 75 %; at most 100 rows a second, power mean.") ? 1 : 0,
          1, 0);
    // the row limit and the combining (framework_plan.md, Section 156.7): in the spectrogram's dialog only; at 25 rows
    // a second the 93.75 FFTs a second of 2048 points and 75 % overlap go four to a row, 4 x 512 / 48000 s = 42.7 ms
    check("the spectrogram's dialog shows the row limit and the combining (1 = yes)",
          !elements["fft-maxrows"].hidden && !elements["fft-combine"].hidden ? 1 : 0, 1, 0);
    elements["fft-maxrows"].value = "25";
    fire("fft-maxrows");
    let gr = sent.filter(m => m.type === "spectrogram").pop();
    check("the row limit 25 sent with the spectrogram's settings (1 = yes)",
          gr.max_rows === 25 && gr.combine === "mean" && elements["sg-maxrows"].value === "25" ? 1 : 0, 1, 0);
    tbl = elements["fft-table"].innerHTML;
    check("at 25 rows a second the 2048 row gives a new row every 42.7 ms (1 = yes)",
          /<tr data-n="2048" class="current".*?42\.7 ms/.test(tbl) ? 1 : 0, 1, 0);
    elements["fft-combine"].value = "peak";
    fire("fft-combine");
    gr = sent.filter(m => m.type === "spectrogram").pop();
    check("the peak hold sent, the limit kept (1 = yes)", gr.combine === "peak" && gr.max_rows === 25 ? 1 : 0, 1, 0);
    check(`the basis line names them ("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.endsWith("at most 25 rows a second, peak hold.") ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0,
        {spectrogram: Object.assign({}, state0.spectrogram, {max_rows: 10, combine: "mean"})})));
    check("the state followed into the lists: 10 rows a second, power mean (1 = yes)",
          elements["sg-maxrows"].value === "10" && elements["sg-combine"].value === "mean" ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0,
        {spectrogram: Object.assign({}, state0.spectrogram, {max_rows: 100, combine: "mean"})})));""")

# ---- the interface notes ------------------------------------------------------------------------------------------------
IF = "notes/framework/interfaces.md"
edit(IF, r"""| `spectrogram` | `nfft` (a power of two from 16 to 2^24; the page offers 16 to 1048576), `window` (as for the spectrum), `overlap` (0, 0.5, 0.75 or 0.875 of a segment), `channel` (input channel, from 0) |""",
     r"""| `spectrogram` | `nfft` (a power of two from 16 to 2^24; the page offers 16 to 1048576), `window` (as for the spectrum), `overlap` (0, 0.5, 0.75 or 0.875 of a segment), `channel` (input channel, from 0), `max_rows` (the most rows a second: 100, 50, 25, 10 or 5; framework_plan.md, Section 156.7), `combine` (`mean`, a row the mean of its segments' power, or `peak`, each bin's largest power); a value outside these lists is left out |""")
edit(IF, r"""starts every `nfft (1 - overlap)` samples. When segments would come faster than 100 per second, consecutive segments
are averaged (power) into one row, and `rows_averaged` says how many.""",
     r"""starts every `nfft (1 - overlap)` samples. When segments would come faster than `max_rows` a second (100 unless the
user chose 50, 25, 10 or 5 in the FFT dialog, Section 8.7), consecutive segments are combined into one row, the mean of
their power or, with `combine` `peak`, each bin's largest power, and `rows_averaged` says how many.""")
edit(IF, r"""
### 8.8 A frequency or a level stepped digit by digit""",
     r"""
**The spectrogram's row limit and combining** (framework_plan.md, Section 156.7, the user's choices). For the
spectrogram the dialog shows two more lists, `fft-maxrows` (Rows a second, at most: 100, 50, 25, 10 or 5) and
`fft-combine` (Combined by: Power mean or Peak hold), with their labels `fft-maxrows-l` and `fft-combine-l`, hidden for
the other targets. They mirror two hidden lists of the page, `sg-maxrows` and `sg-combine`, the target's `maxRows` and
`combine`, as the window list mirrors `sg-window`; a change sets the hidden list and calls `changed`, which sends the
spectrogram's message with `max_rows` and `combine` (Section 8). The column New row every then gives
$k h / f_\mathrm{s}$ with $k = \lceil f_\mathrm{s} / (h L) \rceil$ for the limit $L$, the gateway's own expression, and
the basis line ends with the limit and the combining ("at most 25 rows a second, peak hold"). The state's
`spectrogram.max_rows` and `spectrogram.combine` are followed into the hidden lists, and a preset keeps both in its
`spectrogram` section (preset_file_format.md, Section 7.3). `frontend/checks/page_logic_check.js` checks that the lists
show for the spectrogram only, that a choice of 25 and of the peak hold is sent, that the 2048 row then reads 42.7 ms,
and that the state is followed.

### 8.8 A frequency or a level stepped digit by digit""")

PF = "notes/framework/preset_file_format.md"
edit(PF, r"""| `spectrogram` | `nfft`, `window`, `overlap`, `channel` | A power of two, 16 to 1048576; a window as above; 0, 0.5, 0.75 or 0.875; the input, from 1 |""",
     r"""| `spectrogram` | `nfft`, `window`, `overlap`, `channel`, `max_rows`, `combine` | A power of two, 16 to 1048576; a window as above; 0, 0.5, 0.75 or 0.875; the input, from 1; the most rows a second, 100, 50, 25, 10 or 5; `mean` or `peak` (framework_plan.md, Section 156.7) |""")


def main():
    root = Path(sys.argv[1])
    out = {}
    for rel, pairs in EDITS.items():
        raw = (root / rel).read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in pairs:
            if text.count(old) != 1:
                sys.exit(f"{rel}: found {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        out[rel] = (text.replace("\n", "\r\n") if crlf else text)
    # the reference state's spectrogram, every snapshot: the two new settings at their defaults
    ref = "gateway/checks/data/main_gateway.json"
    raw = (root / ref).read_bytes().decode("utf-8")
    pat = re.compile(r'("spectrogram": \{"nfft": [^,]+, "window": "[^"]+", "overlap": [^,]+, "channel": \d+)')
    n = len(pat.findall(raw))
    if n != 35:
        sys.exit(f"{ref}: {n} spectrogram snapshots, 35 expected")
    out[ref] = pat.sub(r'\1, "max_rows": 100, "combine": "mean"', raw)
    for rel, text in out.items():
        (root / rel).write_bytes(text.encode("utf-8"))
        print("written", rel)


if __name__ == "__main__":
    main()
