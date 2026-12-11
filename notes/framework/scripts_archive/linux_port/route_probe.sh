# Shell functions for the Linux test machine (plan Section 37.9): `probe <label>` prints PipeWire's input routes and
# the route in use, the stream tags of the converters 0x08 and 0x11 (which one records), the input's mixer values and
# the Mic Jack; `links` prints what the engine's capture stream is linked to. Use: . route_probe.sh; probe "before"
# One reading: PipeWire's input routes, the converters' stream tags, the input's mixer values, the jack.
probe() {
  echo "--- $1"
  pw-dump 2>/dev/null | ~/anaconda3/bin/python -c '
import json,sys
for o in json.load(sys.stdin):
    i=o.get("info") or {}; p=i.get("props") or {}
    if o.get("type","").endswith("Device") and p.get("device.api")=="alsa":
        for r in (i.get("params") or {}).get("EnumRoute",[]):
            if r.get("direction")=="Input": print("  route", r.get("index"), r.get("name"), "available", r.get("available"))
        for r in (i.get("params") or {}).get("Route",[]):
            if r.get("direction")=="Input": print("  ACTIVE", r.get("index"), r.get("name"), "volume", (r.get("props") or {}).get("channelVolumes"))'
  awk '/^Node 0x(08|11) /{n=$2} /Converter: stream=/{if(n!=""){print "  converter " n ": " $0; n=""}}' /proc/asound/card0/codec#0
  for c in "Mic Boost" "Internal Mic Boost" Capture; do printf "  %-20s %s\n" "$c" "$(amixer -c PCH sget "$c" | grep -m1 -oE "\[-?[0-9.]+dB\]")"; done
  echo "  Mic Jack $(amixer -c PCH cget iface=CARD,name='Mic Jack' | grep -oE 'values=[a-z]+')"
}
links() {
  pw-dump 2>/dev/null | ~/anaconda3/bin/python -c '
import json,sys
d=json.load(sys.stdin); names={}
for o in d:
    if o.get("type","").endswith("Node"): names[o["id"]]=((o.get("info") or {}).get("props") or {}).get("node.name")
for o in d:
    if o.get("type","").endswith("Link"):
        i=o.get("info") or {}; b=i.get("input-node-id")
        if names.get(b)=="alsa_capture.engine": print("  engine capture <-", names.get(i.get("output-node-id")), i.get("state"))'
}
