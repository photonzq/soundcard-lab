"""Plan Section 159.58: build_apk.sh renames the resource table's package to the application id as well as the
manifest's (aapt2 link --rename-resources-package), so that MainActivity's lookups by name, getIdentifier(name, type,
getPackageName()), find the console's Expand and Collapse icons and the title bar's icon.

    python edit_resources_package.py [ROOT]     (default: the repository this script lies in)
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
p = ROOT / "android/build_apk.sh"
OLD = '''"$tools/aapt2" link -o "$work/base.apk" -I "$platform" --manifest "$here/AndroidManifest.xml" \\
    --min-sdk-version "$min_sdk" --target-sdk-version "$target_sdk" --version-code "$version_code" \\
    --version-name "$version_name" \\
    --rename-manifest-package "$app_id" -A "$work/assets" $debug_mode "$work/resources.zip"
'''
NEW = '''# The application id for the manifest and for the resource table alike: the Java code looks its icons up by name in
# the app's own package (getIdentifier(name, type, getPackageName())), which finds nothing while the table keeps the
# manifest's own package, scm.app (framework_plan.md, Section 159.58). The resources' ids stay as they are.
"$tools/aapt2" link -o "$work/base.apk" -I "$platform" --manifest "$here/AndroidManifest.xml" \\
    --min-sdk-version "$min_sdk" --target-sdk-version "$target_sdk" --version-code "$version_code" \\
    --version-name "$version_name" \\
    --rename-manifest-package "$app_id" --rename-resources-package "$app_id" -A "$work/assets" $debug_mode \\
    "$work/resources.zip"
'''
s = p.read_bytes().decode("utf-8")
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
if s.count(OLD) != 1:
    sys.exit(f"{p}: the aapt2 link lines are there {s.count(OLD)} times")
s = s.replace(OLD, NEW)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"{p}: --rename-resources-package added")
