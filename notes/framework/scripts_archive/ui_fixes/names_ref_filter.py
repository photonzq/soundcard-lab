"""Hand edit of the frozen reference data gateway/checks/data/filter_messages.json for the renamed preset labels
(ui_audit.md, FLT-13): each old label replaced by the new one, nothing else touched. Prints the count of each."""
import sys

path = sys.argv[1]
data = open(path, "rb").read()
pairs = [
    ('"ac coupling at 1 Hz, first order (the corner of HP\'s analysers)"', '"AC coupling, 1 Hz"'),
    ('"ac coupling at 4.1 Hz, second order (like the APx515\'s)"', '"AC coupling, 4.1 Hz"'),
    ('"audio band, 20 Hz to 20 kHz (fourth- and eighth-order Butterworth)"', '"Audio band, 20 Hz to 20 kHz"'),
]
for old, new in pairs:
    o, n = old.encode("utf-8"), new.encode("utf-8")
    print(f"{data.count(o):3d} x {old} -> {new}")
    data = data.replace(o, n)
open(path, "wb").write(data)
