**The swap, made safe after a near miss.** When build 2038+ab3bc42a was put in place on 30 December,
`Remove-Item -Recurse` on `soundcardlab` deleted the old build's files but not the folder, which another process held
open although no program ran from it, as an Explorer window or a shell whose current folder it is holds a folder. The
new folder then could not take the name, and the runnable build was missing until the new build's files were moved
into the empty folder and checked against the zip (`compare_package_zips.py`, all 136 files the same).
`refresh_package_windows.ps1` swapped the same way, deleting the old folder before moving the new one in. It now
renames the old folder aside first, which fails whole and leaves the folder as it was while anything holds it; only
then does the new folder take the name, and the old one is deleted last, where a failure only leaves it beside the new
one. It also copies the zip beside the builds and removes its export before it looks for a running program, so that
both happen when the swap has to wait for the program to close. The check
`scripts_archive/multitone_presets/refresh_swap_check.ps1` runs the script's own swap lines on scratch folders, and all
16 of its checks pass. With nothing holding the old build, the new one takes its place and nothing is left over. With
a process sitting in the old folder, the swap stops with its message and leaves the old build whole and the new one
where it was unpacked; with that process stopped, the swap succeeds. The swap as it was before, under the same hold,
deletes every file of the old build and leaves its folder empty, as on 30 December. A refresh with the new script,
which builds a package, has not run yet.
