The first refresh with the new script built the package of main `1938ebfd`, build 2045, without a warning, and its
swap then did what it now should. Nothing ran from the installed build 2038, but an Explorer window was open on its
folder, and Windows refused to rename the folder aside. The script stopped with its message: build 2038 stayed whole
and runnable, and build 2045 stayed where it was unpacked. Once that window was closed, the swap's three steps ran by
hand and went through: the old folder renamed aside, the new one moved into its name, the old one deleted. The
installed folder was then identical to the zip (`compare_package_zips.py`, all 137 files the same).
