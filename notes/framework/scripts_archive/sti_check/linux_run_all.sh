#!/bin/bash
# The STI build on the Linux computer: rebuild, every engine diagnostic and gateway check (but engine_link_check and
# recorder_check), sti_check with A-21, and the Node page checks; a status file says where it stands.
B=$HOME/scm-work/sti
echo "start $(date -Is)" > $B/status
checks=$(cd $B/build/gateway && ls -- *_check | grep -vE "^(engine_link_check|recorder_check)$" | tr "\n" " ")
$B/tools/nuc_checks.sh $B/src $B/build $checks > $B/checks.out 2>&1
echo "checks done $(date -Is)" >> $B/status
GATEWAY_SOURCE_DIR=$B/src/gateway $B/build/gateway/sti_check $B/a21.fb > $B/sti_a21.log 2>&1; echo "sti_check with A-21 exit $?" >> $B/status
cd $B/src/frontend && for c in checks/*.js; do node $c > $B/node_$(basename $c .js).log 2>&1; echo "$(basename $c) exit $?" >> $B/node.out; done
echo "node done $(date -Is)" >> $B/status
