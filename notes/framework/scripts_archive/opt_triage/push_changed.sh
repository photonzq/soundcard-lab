#!/bin/bash
# Copies the files given (paths from the repository root) from the working copy on this computer into the "after" tree
# on the Linux computer, line ends made LF there, so that the after tree is the before tree (an export of main) plus
# the changes under test. Run from the repository root: push_changed.sh <ssh host> <after tree> <path> [<path> ...]
set -euo pipefail
host=$1
tree=$2
shift 2
tar cf - "$@" | ssh -o BatchMode=yes "$host" "cd '$tree' && tar xf - && sed -i 's/\r\$//' $*"
echo "copied $# files into $host:$tree"
