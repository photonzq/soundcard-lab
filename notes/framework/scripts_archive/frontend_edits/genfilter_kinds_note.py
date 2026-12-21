"""The Generator filter dialog's Kinds note (frontend/web/genfilter.js, gf-kinds) in the headed form of
framework_plan.md, Section 78.6: infoIcon takes, besides a plain text, a list of parts [kind, text], each built as a span
of class info-head, info-text or info-item through textContent (an item with its bullet), and KINDS_ABOUT becomes such a
list, one head per kind of filter and one for the limits, with the same facts; a number and its unit are
joined by a no-break space, as bubble_tool.py joins them in the pages. Anchored edits; each anchor must occur
once. Run from the repository's root on the commit before the change."""
from pathlib import Path

P = Path("frontend/web/genfilter.js")
OLD_ICON = '''    function infoIcon(id, text, parent) {
        const b = node("button", {type: "button", className: "info", id: id + "-i", textContent: "\\uE946"}, parent);
        b.dataset.info = id;
        b.setAttribute("aria-label", "Information");
        const p = node("span", {className: "info-pop", id, textContent: text}, parent);
        p.setAttribute("popover", "manual");
        return b;
    }'''
NEW_ICON = '''    // The text is a string, or a list of parts [kind, text], kind "head", "text" or "item", built as the spans the
    // other long notes use (style.css: info-head, info-text, info-item; framework_plan.md, Section 78.6).
    function infoIcon(id, text, parent) {
        const b = node("button", {type: "button", className: "info", id: id + "-i", textContent: "\\uE946"}, parent);
        b.dataset.info = id;
        b.setAttribute("aria-label", "Information");
        const p = node("span", {className: "info-pop", id}, parent);
        if (Array.isArray(text)) {
            for (const [kind, t] of text)
                node("span", {className: "info-" + kind, textContent: kind === "item" ? "\\u2022 " + t : t}, p);
        } else p.textContent = text;
        p.setAttribute("popover", "manual");
        return b;
    }'''
OLD_KINDS_START = '    const KINDS_ABOUT = "High-pass and Low-pass take the Filters page\'s families in Type, Butterworth and Bessel " +\n'
OLD_KINDS_END = '"noise, sweeps, the inputs\' pass-through, control outputs and file playback take at most 1023 taps.";\n'
NEW_KINDS = '''    const KINDS_ABOUT = [
        ["head", "High-pass and Low-pass"],
        ["item", "The Filters page's families in Type, Butterworth and Bessel (bilinear), and for Low-pass also Bessel " +
                 "(step-invariant) and Gaussian FIR, of Order 1 to 8 (not for the Gaussian FIR), 3 dB down at the " +
                 "Corner, -3 dB (Hz)."],
        ["item", "A filter holds one step-invariant Bessel."],
        ["head", "Peaking, Notch, Low shelf and High shelf"],
        ["item", "Second-order sections of the Audio EQ Cookbook at the Frequency (Hz), with Q (0.1 to 100) as there " +
                 "and the Gain (dB); the shelves' frequency is where they reach half their gain in dB."],
        ["head", "Graphic equaliser"],
        ["item", "A peaking section per band at the base-10 centres of IEC 61260-1: 10 octave bands from 31.5 Hz or 31 " +
                 "third-octave bands from 20 Hz (Bands: Octave or Third-octave)."],
        ["item", "Q = √r/(r − 1) for the ratio r between neighbouring centres (10^0.3 or 10^0.1), so that neighbours " +
                 "cross where each is at half its gain in dB."],
        ["item", "Gains are within ±18 dB; a band at 0 dB adds nothing, and a band at or above 0.45 fs is left out, fs " +
                 "being the output's sample rate."],
        ["head", "FIR from a response"],
        ["item", "A linear-phase FIR (as SciPy's firwin2, Hann window) through the Points (Hz dB, …), each a frequency " +
                 "in Hz and a level in dB, separated by commas, the level linear in dB against log frequency and held " +
                 "beyond the first and last point."],
        ["item", "An odd number of Taps L from 15 to 4095 delays everything by (L − 1)/(2 fs), and features narrower " +
                 "than about 2 fs/L are lost."],
        ["head", "Coefficients (imported)"],
        ["item", "Second-order sections, zeros and poles with a gain, or FIR taps of any length and shape, designed with " +
                 "another tool at the output's sample rate, pasted or loaded from a .csv or .txt file."],
        ["head", "Limits"],
        ["item", "A filter holds at most 48 sections and 4095 taps; white and pink noise, sweeps, the inputs' " +
                 "pass-through, control outputs and file playback take at most 1023 taps."],
    ];
'''


def main():
    s = P.read_text(encoding="utf-8")
    if s.count(OLD_ICON) != 1:
        raise SystemExit("infoIcon not found once")
    s = s.replace(OLD_ICON, NEW_ICON)
    a = s.index(OLD_KINDS_START)
    b = s.index(OLD_KINDS_END, a) + len(OLD_KINDS_END)
    if s.count(OLD_KINDS_START) != 1:
        raise SystemExit("KINDS_ABOUT not found once")
    s = s[:a] + NEW_KINDS + s[b:]
    P.write_text(s, encoding="utf-8", newline="\n")
    print("genfilter.js: infoIcon takes parts; KINDS_ABOUT under heads")


if __name__ == "__main__":
    main()
