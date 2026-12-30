"""Updates the generator check's reference (gateway/checks/data/gen_messages.json) for the tone messages that refuse a
frequency or level that is not a number before taking anything (gateway/src/generator.cpp, gen_tone_message and
gen_extra_tone_message; plan Section 174.4), as the user asked:

- step 3, {"type": "tone", "dbfs": null}, keeps tone 1's level at -10 dBFS, where the old code stored NaN;
- step 4 sends {"type": "tone", "on": false} without a level, which the old code refused while the NaN was kept, and
  still switches tone 1 off;
- two steps after step 2 for tone 3 (index 2): {"freq_hz": null}, refused with its frequency kept, then
  {"on": true} without a frequency, which the old code refused and which now plays it as step 1 did.

The file is one line of JSON that Python's json module writes byte for byte as read; it is checked to be so before
and written the same way. Run from the repository's root:

    python gen_reference_tone_nan.py"""
import copy
import json

P = "gateway/checks/data/gen_messages.json"


def main():
    with open(P, encoding="utf-8") as f:
        raw = f.read()
    d = json.loads(raw)
    assert json.dumps(d) == raw, "the file is not as json.dumps writes it"
    steps = d["steps"]
    assert steps[2]["step"] == {"msg": {"type": "tone", "index": 1, "channels": "abc"}}
    assert steps[3]["step"] == {"msg": {"type": "tone", "dbfs": None}}
    assert steps[4]["step"] == {"msg": {"type": "tone", "dbfs": -10, "on": False}}
    assert steps[1]["step"]["msg"]["index"] == 2 and steps[1]["commands"][0][0] == 20
    # step 3: the level kept
    assert steps[3]["fields"]["tone"]["dbfs"] != steps[3]["fields"]["tone"]["dbfs"]  # NaN
    steps[3]["fields"]["tone"]["dbfs"] = -10.0
    # step 4: off without a level
    steps[4]["step"]["msg"] = {"type": "tone", "on": False}
    # two steps for tone 3 after step 2
    refused = copy.deepcopy(steps[2])
    refused["step"] = {"msg": {"type": "tone", "index": 2, "freq_hz": None}}
    refused["commands"] = []
    refused["fields"]["tones"][1]["message"] = "frequency or level is not a number"
    again = copy.deepcopy(steps[2])
    again["step"] = {"msg": {"type": "tone", "index": 2, "on": True}}
    again["commands"] = copy.deepcopy(steps[1]["commands"])
    refused["request_message"] = again["request_message"] = steps[3]["request_message"]  # "": a new message clears it
    steps[3:3] = [refused, again]
    out = json.dumps(d)
    with open(P, "w", encoding="utf-8", newline="") as f:
        f.write(out)
    print(f"{P}: {len(steps)} steps")


if __name__ == "__main__":
    main()
