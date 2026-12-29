"""The user's two design fixes on the main screen: the lock icon grey, and the console's Expand as an icon, not a word.
MainActivity.java tints the lock and the new icon button with the theme's own secondary text colour
(android:textColorSecondary), and the button shows android/res/drawable/ic_console_expand.xml or
ic_console_collapse.xml, four corner marks pointing outward or inward, drawn for the app; android_main_screen.md
records both. Every anchor must occur once, else nothing is written; line endings kept. Run from the repository's
root: python <this script>
"""
import sys
import textwrap
from pathlib import Path

ACT = "android/src/scm/app/MainActivity.java"
NOTE = "notes/framework/android_main_screen.md"

EDITS = {
    ACT: [
        ("""import android.content.pm.PackageManager;
""",
         """import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.content.res.TypedArray;
"""),
        ("""    private TextView expand;
""",
         """    private ImageButton expand;
"""),
        ("""        lock.setImageResource(android.R.drawable.ic_lock_lock);
        lock.setBackground(null);""",
         """        lock.setImageResource(android.R.drawable.ic_lock_lock);
        lock.setImageTintList(secondaryTint());  // grey, the user's choice: the theme's secondary text colour
        lock.setBackground(null);"""),
        ("""        // The console: a header with Expand, then the remaining height.
        row = row();
        final TextView consoleLabel = smallLabel("Console");
        row.addView(consoleLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        expand = new TextView(this);
        expand.setText("Expand");
        expand.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        expand.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);
        expand.setPadding(dp(16), 0, 0, 0);
        expand.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                setExpanded(!expanded);
            }
        });
        row.addView(expand, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(30)));""",
         """        // The console: a header with the Expand icon (the user's choice), then the remaining height.
        row = row();
        final TextView consoleLabel = smallLabel("Console");
        row.addView(consoleLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        expand = new ImageButton(this);
        expand.setImageTintList(secondaryTint());  // grey, as the lock
        expand.setBackground(null);
        expand.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        expand.setPadding(dp(6), dp(3), dp(6), dp(3));
        expand.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                setExpanded(!expanded);
            }
        });
        // a 48 dp wide touch target across the header's 30 dp (android_main_screen.md, "Layout and behaviour")
        row.addView(expand, new LinearLayout.LayoutParams(dp(48), dp(30)));"""),
        ("""        scroll.addView(console);
        root.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
""",
         """        scroll.addView(console);
        root.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        setExpanded(false);  // the icon and its description
"""),
        ("""    private void setExpanded(boolean on) {
        expanded = on;
        controlsScroll.setVisibility(on ? View.GONE : View.VISIBLE);
        expand.setText(on ? "Collapse" : "Expand");
    }""",
         """    private void setExpanded(boolean on) {
        expanded = on;
        controlsScroll.setVisibility(on ? View.GONE : View.VISIBLE);
        // four corner marks pointing outward to expand, inward to collapse (android/res/drawable); the resource by
        // its name, since the build makes no R class
        final int icon = getResources().getIdentifier(on ? "ic_console_collapse" : "ic_console_expand", "drawable",
                                                      getPackageName());
        if (icon != 0) expand.setImageResource(icon);
        expand.setContentDescription(on ? "Collapse the console" : "Expand the console");
    }"""),
        ("""    /** A thin divider between the groups, in the theme's own divider colour. */""",
         """    /** The theme's own secondary text colour, the grey of the lock and the console's icon (the user's choice). */
    private ColorStateList secondaryTint() {
        final TypedArray a = getTheme().obtainStyledAttributes(new int[] {android.R.attr.textColorSecondary});
        try {
            final ColorStateList c = a.getColorStateList(0);
            return c != null ? c : ColorStateList.valueOf(Color.GRAY);
        } finally {
            a.recycle();
        }
    }

    /** A thin divider between the groups, in the theme's own divider colour. */"""),
    ],
}


def rewrap(text, start):
    lines = text.split("\n")
    i = next(k for k, line in enumerate(lines) if line.startswith(start))
    j = i + 1
    while j < len(lines) and lines[j].startswith("  ") and not lines[j].startswith("- "):
        j += 1
    body = " ".join(line.strip() for line in lines[i:j])[2:]
    wrapped = textwrap.fill(body, width=120, initial_indent="- ", subsequent_indent="  ",
                            break_long_words=False, break_on_hyphens=False)
    return "\n".join(lines[:i] + wrapped.split("\n") + lines[j:])


NOTE_EDITS = [
    ("with Android's lock icon,", "with Android's lock icon in the theme's grey (its secondary text colour, the user's choice),"),
    ("The console has a 30 dp header with the words Expand and Collapse rather than a symbol, whose glyph not every "
     "phone's font draws; Expand",
     "The console has a 30 dp header with an icon in the same grey, the user's choice: four corner marks pointing "
     "outward, and inward once expanded, drawn for the app as vectors (`android/res/drawable/ic_console_expand.xml` and "
     "`ic_console_collapse.xml`) rather than taken from a font or an icon set, with a 48 dp wide touch target; Expand"),
]

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != 1:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:70]!r}")
        data = data.replace(o, n)
    out[path] = data

note = Path(NOTE).read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in note else "\n"
flat = note.replace("\r\n", "\n")
# the bullets are compared with their lines joined, since an anchor may span a line break
for start in ("- The network and the port are fields while stopped", "- The console has a 30 dp header"):
    lines = flat.split("\n")
    i = next(k for k, line in enumerate(lines) if line.startswith(start))
    j = i + 1
    while j < len(lines) and lines[j].startswith("  ") and not lines[j].startswith("- "):
        j += 1
    joined = " ".join(line.strip() for line in lines[i:j])
    for old, new in NOTE_EDITS:
        if old in joined:
            joined = joined.replace(old, new)
    lines[i:j] = [joined]
    flat = "\n".join(lines)
    flat = rewrap(flat, start)
for old, new in NOTE_EDITS:
    if new not in " ".join(flat.split()):
        sys.exit(f"note: the change {old[:50]!r} was not made; nothing written")
out[NOTE] = flat.replace("\n", nl)

for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)
