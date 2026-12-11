"""Make the input-controls checks' sample data from what the Linux test machine gave: its codec description
(/proc/asound/card0/codec#0, copied as it is) and its pw-dump, cut down to the three objects the engine reads (the
default metadata's audio source, the source node, the ALSA device) and to the fields it reads, so that no host, user
or path name of the machine is kept. Arguments: the folder holding codec0.txt and pwdump_full.json, and the output
folder (data/ beside this script).
"""
import json
import pathlib
import sys

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
(out / "codec_alc283.txt").write_bytes((src / "codec0.txt").read_bytes())

full = json.loads((src / "pwdump_full.json").read_text(encoding="utf-8"))
NODE_KEYS = ("node.name", "device.id", "api.alsa.pcm.card", "card.profile.device", "media.class")
DEV_KEYS = ("device.api", "device.name", "api.alsa.card", "device.description")
ROUTE_KEYS = ("index", "direction", "name", "description", "available", "devices", "device", "priority")
kept = []
for o in full:
    t = o.get("type", "")
    info = o.get("info") or {}
    props = info.get("props") or {}
    if t.endswith("Metadata") and (o.get("props") or {}).get("metadata.name") == "default":
        kept.append({"id": o["id"], "type": t, "props": {"metadata.name": "default"},
                     "metadata": [m for m in o.get("metadata", []) if m.get("key") == "default.audio.source"]})
    elif t.endswith("Node") and props.get("media.class") == "Audio/Source":
        p0 = ((info.get("params") or {}).get("Props") or [{}])[0]
        kept.append({"id": o["id"], "type": t, "info": {"props": {k: props[k] for k in NODE_KEYS if k in props},
                     "params": {"Props": [{k: p0[k] for k in ("volume", "channelVolumes", "softVolumes", "mute")
                                           if k in p0}]}}})
    elif t.endswith("Device") and props.get("device.api") == "alsa":
        params = info.get("params") or {}
        def cut(r):
            c = {k: r[k] for k in ROUTE_KEYS if k in r}
            if "props" in r:
                c["props"] = {k: r["props"][k] for k in ("channelVolumes", "softVolumes", "volumeBase", "volumeStep",
                                                         "mute") if k in r["props"]}
            return c
        kept.append({"id": o["id"], "type": t, "info": {"props": {k: props[k] for k in DEV_KEYS if k in props},
                     "params": {"EnumRoute": [cut(r) for r in params.get("EnumRoute", [])],
                                "Route": [cut(r) for r in params.get("Route", [])]}}})
(out / "pwdump_alc283.json").write_text(json.dumps(kept, indent=1), encoding="utf-8", newline="\n")
print("kept", len(kept), "objects")
