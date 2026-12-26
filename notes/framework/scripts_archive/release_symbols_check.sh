#!/bin/sh
# Plan Section 43.3, item 5: what stripping does to the Linux package, run on the Linux build machine. For each of the
# four programs, the size unstripped (the build folder's) and stripped (the package's), the number of debug sections
# and of functions in the symbol table; then a small program built and stripped both ways, to show that
# backtrace_symbols_fd, which the crash report uses (engine/src/crash_report.cpp), prints the same module and offset
# either way, and that addr2line finds the function from that offset only in the unstripped file.
# Usage: release_symbols_check.sh <package build folder> <package folder name under _CPack_Packages/Linux/TGZ>
set -eu
B="$1"
P="$B/_CPack_Packages/Linux/TGZ/$2"
for pair in "engine bin/engine" "gateway bin/gateway" "recorder bin/recorder" "soundcardlab soundcardlab"; do
    set -- $pair
    u=$(find "$B" -path "*/_CPack_Packages" -prune -o -type f -name "$1" -perm -u+x -print | head -1)
    s="$P/$2"
    printf "%-12s unstripped %9s  stripped %9s  debug sections: %s  functions in the symbol table: %s\n" "$1" \
        "$(stat -c %s "$u")" "$(stat -c %s "$s")" "$(readelf -S "$u" | grep -c '\.debug_' || true)" \
        "$(readelf -s "$u" | grep -c ' FUNC ' || true)"
done
T=$(mktemp -d)
cat > "$T/t.c" <<'EOF'
#include <execinfo.h>
static __attribute__((noinline)) void inner(void) { void* f[8]; int n = backtrace(f, 8); backtrace_symbols_fd(f, n, 1); }
__attribute__((noinline)) void outer(void) { inner(); }
int main(void) { outer(); return 0; }
EOF
gcc -O2 -o "$T/t" "$T/t.c"
cp "$T/t" "$T/t_stripped"
strip "$T/t_stripped"
echo "== unstripped"; "$T/t" | head -2
echo "== stripped"; "$T/t_stripped" | head -2
off=$("$T/t_stripped" | head -1 | sed -n 's/.*(+\(0x[0-9a-f]*\)).*/\1/p')
echo "== addr2line at $off: unstripped $(addr2line -f -e "$T/t" "$off" | head -1), stripped $(addr2line -f -e "$T/t_stripped" "$off" | head -1)"
rm -rf "$T"
