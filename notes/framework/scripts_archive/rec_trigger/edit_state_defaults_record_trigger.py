"""gateway/src/state_defaults.inc: the record part's new fields (recording.md, Section 7; interfaces.md, Section 15.6):
estimate.event_bytes, and settings.post, settings.trigger (the scope's default trigger) and settings.trigger_own, one
literal per line as the file keeps them. Argument: the repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "gateway/src/state_defaults.inc"
s = p.read_text(encoding="utf-8")
pairs = [
("""          R"json("bytes":null,"bytes_per_s":null,"free_bytes":416007442432,"free_seconds":null,)json"
          R"json("limit_seconds":null,"seconds":null,"streams":{})json\"""",
 """          R"json("bytes":null,"bytes_per_s":null,"event_bytes":null,"free_bytes":416007442432,"free_seconds":null,)json"
          R"json("limit_seconds":null,"seconds":null,"streams":{})json\""""),
("""          R"json("dir":"~/soundcard-recordings","export":"none","limit_gb":null,"pre":0.0,"seconds":null,)json"
          R"json("streams":"input")json\"""",
 """          R"json("dir":"~/soundcard-recordings","export":"none","limit_gb":null,"post":10.0,"pre":0.0,"seconds":null,)json"
          R"json("streams":"input",)json"
          R"json("trigger":{)json"
            R"json("channel":0,"gen_phase_deg":0.0,"gen_tone":0,"high":0.5,"hysteresis":0.0,"level":0.0,"low":-0.5,)json"
            R"json("pulse_condition":"shorter","pulse_negative":false,"slope":"rising","type":"edge",)json"
            R"json("width_max":0.002,"width_min":0.001,"window_when":"exit")json"
          R"json(},)json"
          R"json("trigger_own":false)json\""""),
]
for a, b in pairs:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
