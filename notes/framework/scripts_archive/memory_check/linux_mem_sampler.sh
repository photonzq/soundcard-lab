#!/bin/sh
# Samples the memory and the handles of the engine and the gateway once a minute, reading /proc only, for as long as
# both run: for each, the heap (RssAnon), the shared memory it holds (RssShmem), the resident total (VmRSS), its private
# dirty memory (Private_Dirty of smaps_rollup), VmData, the threads, the open file descriptors, the memory mappings, the
# mappings of the engine's shared-memory segments and those of them already deleted (a segment removed but still mapped
# keeps its memory), and the CPU ticks used; then the gateway's TCP connections on its port by state, and the engine's
# segments in /dev/shm with their total size. A leak shows as a steady rise of the heap, the private memory, the
# descriptors, the mappings or the connections left in CLOSE-WAIT, not as the steps of a buffer filling.
#
#   linux_mem_sampler.sh <engine pid> <gateway pid> <port> <output file> [seconds between samples, default 60]
set -u
E=$1; G=$2; PORT=$3; OUT=$4; DT=${5:-60}
one() {  # pid name
    p=$1
    a=$(awk '/^RssAnon/{print $2}' /proc/$p/status)
    s=$(awk '/^RssShmem/{print $2}' /proc/$p/status)
    r=$(awk '/^VmRSS/{print $2}' /proc/$p/status)
    d=$(awk '/^VmData/{print $2}' /proc/$p/status)
    th=$(awk '/^Threads/{print $2}' /proc/$p/status)
    pd=$(awk '/^Private_Dirty/{print $2}' /proc/$p/smaps_rollup)
    fd=$(ls /proc/$p/fd | wc -l)
    mp=$(wc -l < /proc/$p/maps)
    sh=$(grep -c '/dev/shm/scm' /proc/$p/maps)
    dl=$(grep '/dev/shm/scm' /proc/$p/maps | grep -c '(deleted)')
    cpu=$(awk '{print $14 + $15}' /proc/$p/stat)
    printf ' %s anon_kB=%s shmem_kB=%s rss_kB=%s priv_dirty_kB=%s data_kB=%s threads=%s fds=%s maps=%s shm_maps=%s shm_deleted=%s cpu_ticks=%s' \
        "$2" "$a" "$s" "$r" "$pd" "$d" "$th" "$fd" "$mp" "$sh" "$dl" "$cpu"
}
while [ -d /proc/$E ] && [ -d /proc/$G ]; do
    line=$(date +%Y-%m-%dT%H:%M:%S)
    line="$line$(one $E engine)$(one $G gateway)"
    est=$(ss -tn state established "( sport = :$PORT )" | tail -n +2 | wc -l)
    cw=$(ss -tn state close-wait "( sport = :$PORT )" | tail -n +2 | wc -l)
    shm=$(ls /dev/shm | grep -c '^scm-')
    shmkb=$(du -sk /dev/shm 2>/dev/null | awk '{print $1}')
    echo "$line tcp_established=$est tcp_close_wait=$cw shm_files=$shm shm_kB=$shmkb" >> "$OUT"
    sleep "$DT"
done
echo "$(date +%Y-%m-%dT%H:%M:%S) stopped: engine or gateway gone" >> "$OUT"
