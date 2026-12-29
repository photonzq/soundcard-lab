"""The user's remark that the main screen had too many different greys, and the choice of no more than three levels:
every text, icon and line of the app's own takes one of the theme's three text colours. Level 1, textColorPrimary:
what is read (the state words, the line of pages open, the values, the console). Level 2, textColorSecondary: what
labels (the small labels, the line under the address, the outline mark, the lock, the console's icon). Level 3,
textColorTertiary: what is inactive or only structure ("- Not running -", "- Stopping -", the unselected addresses, the
dividers). The large address stays white, the user's earlier choice; the buttons, fields and switches keep the theme's
own drawing, their disabled look included. Edits MainActivity.java, android_main_screen.md and its figure, whose
greys are brought to three to match. Every anchor must occur the stated number of times, else nothing is written;
line endings kept. Run from the repository's root: python <this script>
"""
import sys
import textwrap
from pathlib import Path

ACT = "android/src/scm/app/MainActivity.java"
NOTE = "notes/framework/android_main_screen.md"
FIG = "notes/framework/figures/android_main_screen.svg"

EDITS = {
    ACT: [
        ("""     * its --error for a recording (frontend/web/style.css, :root[data-theme="dark"]); the project palette's grey for
     * the outline of any other state.
     */
    private static final int STATE_ACTIVE = 0xFF6CCB5F;
    private static final int STATE_RECORDING = 0xFFFF99A4;
    private static final int STATE_OTHER = 0xFF6F6F6F;""",
         """     * its --error for a recording (frontend/web/style.css, :root[data-theme="dark"]). The outline of any other state
     * is in the screen's second grey (grey).
     */
    private static final int STATE_ACTIVE = 0xFF6CCB5F;
    private static final int STATE_RECORDING = 0xFFFF99A4;
    /**
     * The screen's three greys, the user's choice of no more than three: the theme's own text colours, primary for what
     * is read, secondary for what labels, tertiary for what is inactive or only structure (grey).
     */
    private static final int GREY_READ = 0;
    private static final int GREY_LABEL = 1;
    private static final int GREY_FAINT = 2;""", 1),
        ("""        address.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        address.setTextIsSelectable(true);""",
         """        address.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        address.setTextColor(grey(GREY_LABEL));
        address.setTextIsSelectable(true);""", 1),
        ("""        gatewayPages = smallLabel(" ");  // a line's room kept, so that nothing moves when the count comes""",
         """        // a line's room kept, so that nothing moves when the count comes; read, so in the state word's grey
        gatewayPages = new TextView(this);
        gatewayPages.setText(" ");
        gatewayPages.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        gatewayPages.setTextColor(grey(GREY_READ));""", 1),
        ("""        lock.setImageTintList(secondaryTint());  // grey, the user's choice: the theme's secondary text colour""",
         """        lock.setImageTintList(grey(GREY_LABEL));  // grey, the user's choice""", 1),
        ("""        expand.setImageTintList(secondaryTint());  // grey, as the lock""",
         """        expand.setImageTintList(grey(GREY_LABEL));  // grey, as the lock""", 1),
        ("""        console.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);""",
         """        console.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        console.setTextColor(grey(GREY_READ));""", 1),
        ("""    /** A state's word after its mark: a filled dot in the given colour, or with 0 an outline in the palette's grey. */
    private static void setState(TextView v, String word, int colour) {
        final SpannableStringBuilder s = new SpannableStringBuilder(colour != 0 ? "\\u25CF " : "\\u25CB ");
        s.setSpan(new ForegroundColorSpan(colour != 0 ? colour : STATE_OTHER), 0, 1,
                  Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);""",
         """    /** A state's word after its mark: a filled dot in the given colour, or with 0 an outline in the labels' grey. */
    private void setState(TextView v, String word, int colour) {
        final SpannableStringBuilder s = new SpannableStringBuilder(colour != 0 ? "\\u25CF " : "\\u25CB ");
        s.setSpan(new ForegroundColorSpan(colour != 0 ? colour : grey(GREY_LABEL).getDefaultColor()), 0, 1,
                  Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);""", 1),
        ("""            final TextView t = bigLine(stopping ? "- Stopping -" : "- Not running -");
            t.setAlpha(0.6f);""",
         """            final TextView t = bigLine(stopping ? "- Stopping -" : "- Not running -");
            t.setTextColor(grey(GREY_FAINT));  // inactive""", 1),
        ("""            if (links.size() > 1 && !link.equals(selectedLink)) t.setAlpha(0.55f);""",
         """            if (links.size() > 1 && !link.equals(selectedLink)) t.setTextColor(grey(GREY_FAINT));  // not selected""", 1),
        ("""    /** A small label, 12 sp in the theme's secondary text colour. */
    private TextView smallLabel(String text) {
        final TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        t.setAlpha(0.7f);
        return t;
    }""",
         """    /** A small label, 12 sp in the labels' grey. */
    private TextView smallLabel(String text) {
        final TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        t.setTextColor(grey(GREY_LABEL));
        return t;
    }""", 1),
        ("""        final TextView value = new TextView(this);
        value.setTypeface(Typeface.DEFAULT_BOLD);""",
         """        final TextView value = new TextView(this);
        value.setTypeface(Typeface.DEFAULT_BOLD);
        value.setTextColor(grey(GREY_READ));""", 1),
        ("""    /** The theme's own secondary text colour, the grey of the lock and the console's icon (the user's choice). */
    private ColorStateList secondaryTint() {
        final TypedArray a = getTheme().obtainStyledAttributes(new int[] {android.R.attr.textColorSecondary});
        try {
            final ColorStateList c = a.getColorStateList(0);
            return c != null ? c : ColorStateList.valueOf(Color.GRAY);
        } finally {
            a.recycle();
        }
    }""",
         """    /**
     * One of the screen's three greys (GREY_READ, GREY_LABEL, GREY_FAINT): the theme's own textColorPrimary,
     * textColorSecondary or textColorTertiary, so that every text, icon and line of the app's own takes one of three
     * levels (the user's choice); the buttons, fields and switches keep the theme's own drawing.
     */
    private ColorStateList grey(int level) {
        final int[] attrs = {android.R.attr.textColorPrimary, android.R.attr.textColorSecondary,
                             android.R.attr.textColorTertiary};
        final TypedArray a = getTheme().obtainStyledAttributes(new int[] {attrs[level]});
        try {
            final ColorStateList c = a.getColorStateList(0);
            return c != null ? c : ColorStateList.valueOf(Color.GRAY);
        } finally {
            a.recycle();
        }
    }""", 1),
        ("""    /** A thin divider between the groups, in the theme's own divider colour. */
    private View divider() {
        final View d = new View(this);
        final TypedValue v = new TypedValue();
        if (getTheme().resolveAttribute(android.R.attr.listDivider, v, true) && v.resourceId != 0)
            d.setBackgroundResource(v.resourceId);
        else d.setBackgroundColor(0x33FFFFFF);
        return d;
    }""",
         """    /** A thin divider between the groups, in the faint grey, the third of the screen's three. */
    private View divider() {
        final View d = new View(this);
        d.setBackgroundColor(grey(GREY_FAINT).getDefaultColor());
        return d;
    }""", 1),
    ],
    FIG: [
        # text and icons in the figure's three greys: #f5f7fa read, #b7c1cc label, #7d8590 faint
        ("    .muted { fill:#9099a4 }", "    .muted { fill:#7d8590 }", 1),
        ("    .log { white-space:pre; font:12px \"Roboto Mono\",Consolas,monospace; fill:#d7dfe9 }",
         "    .log { white-space:pre; font:12px \"Roboto Mono\",Consolas,monospace; fill:#f5f7fa }", 1),
        ("    .gateway { fill:#9099a4 }\n    .app { fill:#9099a4 }\n    .engine { fill:#9099a4 }",
         "    .gateway { fill:#f5f7fa }\n    .app { fill:#f5f7fa }\n    .engine { fill:#f5f7fa }", 1),
        ('<path d="M16 207h352M16 321h352M16 460h352" stroke="#3a3d41"/>',
         '<path d="M16 207h352M16 321h352M16 460h352" stroke="#7d8590"/>', 1),
        ('      <path d="M134 216v33M250 216v33" stroke="#40464d"/>\n', '', 1),
        ('      <path d="M29 401h326" stroke="#44484d"/>\n', '', 1),
        ('      <path stroke="#aab6c4" stroke-width="1.5" fill="none" d="M342 481v-5h5m3 0h5v5m0 3v5h-5m-3 0h-5v-5"/>',
         '      <path stroke="#b7c1cc" stroke-width="1.5" fill="none" d="M342 481v-5h5m3 0h5v5m0 3v5h-5m-3 0h-5v-5"/>', 1),
        ('      <path stroke="#2b3037" d="M16 497h352"/>\n', '', 1),
        ('style="font-size:24px;fill:#c2cad4"', 'style="font-size:24px;fill:#7d8590"', 1),
        ('<circle cx="280" cy="241" r="3.5" fill="none" stroke="#6F6F6F" stroke-width="1.5"/>',
         '<circle cx="280" cy="241" r="3.5" fill="none" stroke="#b7c1cc" stroke-width="1.5"/>', 1),
        ('<g stroke="#a3aebc" stroke-width="1.5" fill="none">', '<g stroke="#b7c1cc" stroke-width="1.5" fill="none">', 1),
        ('<path fill="#9099a4" d="M71 283l12 7-12 7Z"/>', '<path fill="#7d8590" d="M71 283l12 7-12 7Z"/>', 1),
        ('        <text x="76" y="225" class="label">Engine</text>\n        <text x="192" y="225" class="label">Gateway</text>\n        <text x="308" y="225" class="label">Recorder</text>',
         '        <text x="76" y="220" class="label">Engine</text>\n        <text x="192" y="220" class="label">Gateway</text>\n        <text x="308" y="220" class="label">Recorder</text>', 1),
        ('  <g class="mid">\n    <text x="76" y="246">Stopped</text>\n    <text x="192" y="246">Stopped</text>\n    <text x="308" y="246">Idle</text>\n  </g>',
         '  <g fill="none" stroke="#b7c1cc" stroke-width="1.5">\n    <circle cx="43" cy="235" r="3.5"/>\n    <circle cx="154" cy="235" r="3.5"/>\n    <circle cx="280" cy="235" r="3.5"/>\n  </g>\n  <text x="53" y="240" class="bold">Stopped</text>\n  <text x="164" y="240" class="bold">Stopped</text>\n  <text x="290" y="240" class="bold">Idle</text>', 1),
        ('    <circle cx="43" cy="241" r="3.5" fill="#6CCB5F"/>\n    <text x="53" y="246" class="bold">Running</text>\n    <circle cx="154" cy="241" r="3.5" fill="#6CCB5F"/>\n    <text x="164" y="246" class="bold">Listening</text>',
         '    <circle cx="43" cy="235" r="3.5" fill="#6CCB5F"/>\n    <text x="53" y="240" class="bold">Running</text>\n    <circle cx="154" cy="235" r="3.5" fill="#6CCB5F"/>\n    <text x="164" y="240" class="bold">Listening</text>\n    <text x="192" y="256" class="mid" style="font-size:12px">1 page open</text>', 1),
        ('    <circle cx="280" cy="241" r="3.5" fill="none" stroke="#b7c1cc" stroke-width="1.5"/>\n    <text x="290" y="246" class="bold">Ready</text>',
         '    <circle cx="280" cy="235" r="3.5" fill="none" stroke="#b7c1cc" stroke-width="1.5"/>\n    <text x="290" y="240" class="bold">Ready</text>', 1),
    ],
}

NOTE_EDITS = [
    ("Keep the theme's own colours for the page, the settings, the console and the controls",
     "and the project palette's grey `#6F6F6F` for the outline of a program stopped or idle.",
     "and for the outline of a program stopped or idle the labels' grey below. Every text, icon and line of the app's "
     "own takes one of three greys, the theme's own text colours, the user's choice of no more than three once too many "
     "greys showed: the primary (`textColorPrimary`) for what is read, the state words, the line of pages open, the "
     "values and the console; the secondary (`textColorSecondary`) for what labels, the small labels, the line under "
     "the address, the outline mark, the lock and the console's icon; and the tertiary (`textColorTertiary`) for what "
     "is inactive or only structure, \"- Not running -\", \"- Stopping -\", the unselected addresses and the dividers. "
     "The large address stays white, the user's earlier choice, and the buttons, fields and switches keep the theme's "
     "own drawing, their disabled look included."),
]


def rewrap(text, start):
    lines = text.split("\n")
    i = next(k for k, line in enumerate(lines) if line.startswith(start))
    j = i + 1
    while j < len(lines) and lines[j].strip():
        j += 1
    body = " ".join(line.strip() for line in lines[i:j])
    wrapped = textwrap.fill(body, width=120, break_long_words=False, break_on_hyphens=False)
    return "\n".join(lines[:i] + wrapped.split("\n") + lines[j:])


out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new, count in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != count:
            sys.exit(f"{path}: anchor found {data.count(o)} times, not {count}; nothing written: {old[:70]!r}")
        data = data.replace(o, n)
    if path == ACT and "secondaryTint" in data:
        sys.exit("MainActivity.java: a call of secondaryTint is left; nothing written")
    out[path] = data

note = Path(NOTE).read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in note else "\n"
flat = note.replace("\r\n", "\n")
for start, old, new in NOTE_EDITS:
    lines = flat.split("\n")
    i = next(k for k, line in enumerate(lines) if line.startswith(start))
    j = i + 1
    while j < len(lines) and lines[j].strip():
        j += 1
    joined = " ".join(line.strip() for line in lines[i:j])
    if joined.count(old) != 1:
        sys.exit(f"note: {old[:50]!r} found {joined.count(old)} times; nothing written")
    lines[i:j] = [joined.replace(old, new)]
    flat = rewrap("\n".join(lines), start)
out[NOTE] = flat.replace("\n", nl)

for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)
