#!/system/bin/sh
# Which files make up the engine's file-backed resident memory on a phone (framework_plan.md, Section 159.12): starts the
# engine pushed to /data/local/tmp/scm with its defaults, waits 3 s, sums the resident kilobytes of each mapped file
# from /proc/<pid>/smaps, prints the twelve largest and the count and total of the shared libraries mapped, and stops
# the engine with SIGINT. Run from adb's shell.
cd /data/local/tmp/scm || exit 1
./engine > rss_files.log 2>&1 &
p=$!
sleep 3
awk '/^[0-9a-f]+-[0-9a-f]+ / { name = (NF >= 6) ? $6 : "[anonymous]" }
     /^Rss:/ { rss[name] += $2 }
     END { for (n in rss) printf "%8d kB  %s\n", rss[n], n }' "/proc/$p/smaps" | sort -rn > rss_files.txt
echo "the twelve largest by resident size:"
head -n 12 rss_files.txt
echo "shared libraries mapped: $(grep -c '\.so$' rss_files.txt), resident $(grep '\.so$' rss_files.txt | awk '{s += $1} END {print s}') kB"
echo "of them under /system, /apex, /vendor or /system_ext: $(grep -cE ' /(system|apex|vendor|system_ext)/.*\.so$' rss_files.txt)"
kill -INT "$p"
wait "$p"
echo "engine's exit status $?"
