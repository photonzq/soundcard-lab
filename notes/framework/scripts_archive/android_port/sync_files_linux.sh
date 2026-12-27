#!/bin/sh
# Sends HEAD with only the named files taken from the worktree to the Linux test computer, for a build or a run of the
# checks, while another session's uncommitted work shares the worktree (framework_plan.md, Section 159.26). As
# sync_tree_linux.sh does, the tree goes through a temporary index (the worktree's own index stays untouched), which
# git archive exports with LF line endings; the export is unpacked into ~/scm-work/android-port/<folder>.new and copied
# over ~/scm-work/android-port/<folder> by checksum, so that unchanged files keep their times and ninja rebuilds only
# what changed. Only the named files come from the worktree; every other file under the paths sent is HEAD's.
#
#   sync_files_linux.sh <user@host> <folder> "<paths to send>" <file> [file ...]
#
# Run from the worktree's root. The host is given on the command line only; the repository records no address.
set -eu
[ $# -ge 4 ] || { echo "usage: sync_files_linux.sh <user@host> <folder> \"<paths to send>\" <file> [file ...]" >&2
                  exit 2; }
host=$1
folder=$2
paths=$3
shift 3
idx=$(mktemp)
trap 'rm -f "$idx"' EXIT
GIT_INDEX_FILE=$idx git read-tree HEAD
GIT_INDEX_FILE=$idx git add -- "$@"
tree=$(GIT_INDEX_FILE=$idx git write-tree)
echo "tree $tree"
# shellcheck disable=SC2086  # the paths are words on purpose
git -c core.autocrlf=false -c core.eol=lf archive --format=tar "$tree" $paths |
    ssh -o BatchMode=yes "$host" "set -e; w=\$HOME/scm-work/android-port/$folder; rm -rf \"\$w.new\"; mkdir -p \"\$w.new\" \"\$w\"
        tar xf - -C \"\$w.new\" 2>/dev/null; rsync -rc --delete \"\$w.new/\" \"\$w/\"; rm -rf \"\$w.new\"
        echo \"synced into \$w\""
