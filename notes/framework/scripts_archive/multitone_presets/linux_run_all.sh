#!/bin/bash
# The multitone build (plan Section 123) on the Linux computer: build the tree, every engine diagnostic and gateway
# check (but engine_link_check and recorder_check, which need a live engine or device), and the Node page checks; a
# status file says where it stands. The tree is in $B/src, the build in $B/build, nuc_build.sh and nuc_checks.sh
# (scripts_archive/opt_triage) in $B/tools.
B=$HOME/scm-work/multitone
echo "start $(date -Is)" > $B/status
$B/tools/nuc_build.sh $B/src $B/build > $B/build.out 2>&1
echo "build exit $? $(date -Is)" >> $B/status
checks=$(cd $B/build/gateway && ls -- *_check | grep -vE "^(engine_link_check|recorder_check)$" | tr "\n" " ")
$B/tools/nuc_checks.sh $B/src $B/build $checks > $B/checks.out 2>&1
echo "checks done $(date -Is)" >> $B/status
cd $B/src/frontend && for c in checks/*.js; do node $c > $B/node_$(basename $c .js).log 2>&1; echo "$(basename $c) exit $?" >> $B/node.out; done
echo "node done $(date -Is)" >> $B/status
