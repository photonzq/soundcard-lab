#!/bin/sh
# Sends the android-port worktree's current files, committed or not, to the Linux test computer for the Android build
# (framework_plan.md, Section 159.9, step 1 of the port) or for the Linux build's checks. The files under the given
# paths go into a tree through a temporary index (the worktree's own index stays untouched), which git archive exports
# with LF line endings; the export is unpacked into ~/scm-work/android-port/<folder>.new and copied over
# ~/scm-work/android-port/<folder> by checksum, so that unchanged files keep their times and ninja rebuilds only what
# changed.
#
#   sync_tree_linux.sh <user@host> [worktree] [folder] [paths ...]
#
# The folder defaults to src and the paths to build_android.sh, engine and gateway, what the Android build needs. The
# host is given on the command line only; the repository records no address.
set -eu
[ $# -ge 1 ] || { echo "usage: sync_tree_linux.sh <user@host> [worktree] [folder] [paths ...]" >&2; exit 2; }
host=$1
cd "${2:-.}"
folder=${3:-src}
[ $# -ge 3 ] && shift 3 || shift $#
paths=${*:-build_android.sh engine gateway}
idx=$(mktemp)
trap 'rm -f "$idx"' EXIT
GIT_INDEX_FILE=$idx git read-tree HEAD
# shellcheck disable=SC2086  # the paths are words on purpose
GIT_INDEX_FILE=$idx git add -A -- $paths
tree=$(GIT_INDEX_FILE=$idx git write-tree)
echo "tree $tree"
# shellcheck disable=SC2086
git -c core.autocrlf=false -c core.eol=lf archive --format=tar "$tree" $paths |
    ssh -o BatchMode=yes "$host" "set -e; w=\$HOME/scm-work/android-port/$folder; rm -rf \"\$w.new\"; mkdir -p \"\$w.new\" \"\$w\"
        tar xf - -C \"\$w.new\" 2>/dev/null; rsync -rc --delete \"\$w.new/\" \"\$w/\"; rm -rf \"\$w.new\"
        echo \"synced into \$w\""
