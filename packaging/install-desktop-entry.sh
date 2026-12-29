#!/bin/sh
# Puts soundcardlab into the desktop's application menu for this user (notes/framework/framework_plan.md, Section 177),
# by the freedesktop.org Desktop Entry and Icon Theme specifications that GNOME, KDE and the other desktops follow:
#   ~/.local/share/applications/soundcardlab.desktop          the menu entry; it starts this folder's ./soundcardlab
#                                                              in a terminal, whose window shows the programs' messages
#                                                              and where Ctrl+C stops them
#   ~/.local/share/icons/hicolor/scalable/apps/soundcardlab.svg   its icon (share/soundcardlab.svg of the package)
# ($XDG_DATA_HOME in place of ~/.local/share where it is set.) Nothing outside the home folder is changed and no
# administrator is needed. The entry names this folder: after moving the folder, run the script again.
#
#   ./install-desktop-entry.sh             add the entry, or update it
#   ./install-desktop-entry.sh --remove    take the entry and the icon out again
set -eu
here=$(cd "$(dirname "$0")" && pwd -P)
data=${XDG_DATA_HOME:-$HOME/.local/share}
apps=$data/applications
icons=$data/icons/hicolor/scalable/apps

refresh() {
    # The menu's cache, where the desktop keeps one; desktops without it read the folder directly.
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$apps" 2>/dev/null || true
    fi
}

case "${1:-}" in
    --remove)
        rm -f "$apps/soundcardlab.desktop" "$icons/soundcardlab.svg"
        refresh
        echo "Removed the menu entry and the icon ($apps/soundcardlab.desktop, $icons/soundcardlab.svg)."
        exit 0 ;;
    "") ;;
    *) echo "install-desktop-entry.sh: unknown option $1 (none, or --remove)" >&2; exit 1 ;;
esac

[ -x "$here/soundcardlab" ] || { echo "install-desktop-entry.sh: $here/soundcardlab is not there" >&2; exit 1; }
[ -f "$here/share/soundcardlab.svg" ] || {
    echo "install-desktop-entry.sh: $here/share/soundcardlab.svg is not there" >&2; exit 1; }

# The launcher's path in the Exec key: in double quotes, with \ " ` $ escaped by a backslash (the specification's
# quoting of arguments), then every backslash doubled (its escaping of string values), and % written as %%.
exec_path=$(printf '%s' "$here/soundcardlab" | sed -e 's/[\\"`$]/\\&/g' -e 's/\\/\\\\/g' -e 's/%/%%/g')

mkdir -p "$apps" "$icons"
cp "$here/share/soundcardlab.svg" "$icons/soundcardlab.svg.tmp"
mv "$icons/soundcardlab.svg.tmp" "$icons/soundcardlab.svg"
cat > "$apps/soundcardlab.desktop.tmp" <<EOF
[Desktop Entry]
Type=Application
Name=soundcardlab
GenericName=Sound card measurement
Comment=Spectrum analyser, oscilloscope, generator, lock-in amplifier and frequency response with a sound card
Exec="$exec_path"
Icon=soundcardlab
Terminal=true
Categories=AudioVideo;Audio;
EOF
mv "$apps/soundcardlab.desktop.tmp" "$apps/soundcardlab.desktop"
refresh
echo "Added soundcardlab to the application menu ($apps/soundcardlab.desktop), starting $here/soundcardlab."
echo "Run this script again after moving the folder; --remove takes the entry out."
