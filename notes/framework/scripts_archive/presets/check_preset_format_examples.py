"""Checks every JSON block of notes/framework/preset_file_format.md: that it parses as strict JSON (no NaN or
Infinity, no duplicate keys), that it is a preset (format "soundcard-preset", sections an object), and that each
section holds only the fields the gateway's loader knows (gateway/src/preset.cpp, the `unknown` calls of each
load_ function, listed again below), as the document's Section 7 lists them. Prints one line per block with its value,
its reference and the fields found unknown; exits 1 when a block fails.

    python notes/framework/scripts_archive/presets/check_preset_format_examples.py notes/framework/preset_file_format.md
"""
import json
import re
import sys

# The loader's known fields (gateway/src/preset.cpp), by section and by nested object.
SECTION = {
    "paths": ["data_folder", "calibration", "impedance_set", "tables", "playback"],
    "audio_interface": ["input", "output"],
    "input_controls": ["controls", "route", "channel_map"],
    "input_filter": ["channels"],
    "scope": ["span", "mode", "trigger", "channel", "level", "slope", "position", "holdoff", "hysteresis", "low", "high",
              "window_when", "pulse_condition", "pulse_negative", "width_min", "width_max", "gen_tone",
              "gen_phase_deg", "average"],
    "spectrum": ["nfft", "window", "overlap", "average", "length_by", "count", "seconds", "cross", "pair", "invert",
                 "triggered", "reject_overload", "vector", "units", "octave_bands", "band_power"],
    "spectrogram": ["nfft", "window", "overlap", "channel"],
    "measurements": ["f_lo", "f_hi", "harmonics"],
    "generator": ["rows", "signals", "filters", "passthrough", "fra_outputs"],
    "lockin": ["rate", "means", "stats_window", "demods", "plls", "fast", "ctl"],
    "meters": ["interval_s", "harmonics", "panels", "trend", "histogram"],
    "fra": ["method", "excitation", "outputs", "response", "reference", "normalize", "low_hz", "high_hz", "points",
            "level_dbfs", "level", "settle_ms", "dwell_ms", "sweep_s", "order", "repeats", "trigger_level",
            "timeout_s", "tail_s", "filtered", "gate"],
    "sweeps": ["stimulus", "outputs", "response", "reference", "input", "levels", "freqs", "order", "settle_ms",
               "dwell_ms", "window", "harmonics", "thdn_target_pct", "stops"],
    "impedance": ["mode", "u1", "u2", "input_type", "input_ohm", "outputs", "dbfs", "r", "low_hz", "high_hz", "points",
                  "settle_ms",
                  "dwell_ms", "std", "skip", "interp", "spot_hz", "spot_tau", "ts"],
}
NESTED = {  # (section, member): fields of that object, or of each item of that list
    ("audio_interface", "input"): ["name", "mode", "rate"],
    ("audio_interface", "output"): ["name", "mode", "rate"],
    ("input_controls", "controls"): ["name", "place", "db"],
    ("scope", "average"): ["mode", "length_by", "count"],
    ("spectrum", "octave_bands"): ["on", "bands"],
    ("spectrum", "band_power"): ["on", "lo_hz", "hi_hz"],
    ("generator", "passthrough"): ["margin_ms", "latency_ms", "gain_limit_db"],
    ("lockin", "demods"): ["on", "input", "a", "b", "ref", "ref_index", "freq_hz", "harmonic", "phase_deg", "poles",
                           "tau", "periods", "ratio_to"],
    ("lockin", "plls"): ["on", "channel", "f_start", "bandwidth", "lock_limit", "min_amplitude"],
    ("lockin", "fast"): ["on", "input", "ref", "tone", "freq_hz", "harmonic", "phase_deg", "poles", "tau"],
    ("lockin", "ctl"): ["on", "demod", "quantity", "actuator", "tone", "setpoint", "kp", "ki", "out_min", "out_max",
                        "slew"],
    ("meters", "harmonics"): ["on", "tone", "window"],
    ("meters", "panels"): ["reading", "channel", "unit", "digits", "history", "weighting", "time"],
    ("meters", "trend"): ["reading", "channel", "unit", "weighting", "time"],
    ("meters", "histogram"): ["bins", "lo", "hi", "window_s"],
    ("fra", "gate"): ["start_ms", "end_ms", "taper_ms", "at_peak"],
    ("sweeps", "levels"): ["start_dbfs", "stop_dbfs", "step_db"],
    ("sweeps", "freqs"): ["mode", "start_hz", "stop_hz", "per_decade"],
    ("sweeps", "stops"): ["load_ohm", "thdn_db", "compression_db", "max_vrms", "max_w"],
    ("impedance", "ts"): ["method", "fit_mode", "re_ohm", "diameter_mm", "sd_cm2", "added_mass_g", "box_volume_l"],
}
TABLE_ENTRY = ["file", "channel", "rate_mode", "normalize"]
PLAYBACK_ENTRY = ["file", "channel", "loop", "rate_mode", "stream_rate_mode"]
TONE = ["freq_hz", "dbfs", "outputs", "phase_deg", "on"]
SOURCE_COMMON = ["kind", "on", "outputs", "table", "file_left_out", "level_db", "ramp_ms", "phase_deg", "burst_period",
                 "burst_on"]
KIND_FIELDS = {"wave": ["freq", "duty"], "dc": ["value"], "white": ["seed"], "pink": ["seed"],
               "periodic": ["period", "seed"], "multitone": ["tones", "period"], "mls": ["order"],
               "sweep": ["freq", "freq2", "length", "fade_ms", "repeat"], "pass": ["gain_db", "input"],
               "control": ["scale", "offset", "demod"], "table": ["freq"],
               "stream": ["stream_channel", "stream_rate_mode", "stream_loop", "gain_db"]}
VARIANT = {"wave": "shape", "sweep": "sweep", "white": "distribution", "periodic": "colour", "multitone": "phases",
           "pass": "ring", "control": "quantity", "table": "play"}
ROWS = ["Tone 1", "Tone 2", "Tone 3", "Tone 4", "Source 1", "Source 2", "Source 3", "Source 4", "Source 5", "Source 6",
        "Input 1", "Input 2"]


def unknown(obj, known, where):
    return [f"{where}/{k}" for k in obj if k not in known] if isinstance(obj, dict) else []


def check_preset(p):
    """The fields the loader does not know, as paths in the file; a list of problems besides."""
    bad = []
    if not isinstance(p, dict) or p.get("format") != "soundcard-preset":
        return ["not a preset: format is not soundcard-preset"]
    secs = p.get("sections")
    if not isinstance(secs, dict):
        return ["sections is not an object"]
    for key, sec in secs.items():
        if key not in SECTION:
            bad.append(f"unknown section {key}")
            continue
        bad += unknown(sec, SECTION[key], key)
        for (s, member), known in NESTED.items():
            if s != key or not isinstance(sec, dict) or member not in sec:
                continue
            v = sec[member]
            items = v if isinstance(v, list) else [v]
            for i, it in enumerate(items):
                if it is not None:
                    bad += unknown(it, known, f"{key}/{member}" + (f"/{i}" if isinstance(v, list) else ""))
        if key == "paths":
            for name, e in (sec.get("tables") or {}).items():
                bad += unknown(e, TABLE_ENTRY, f"paths/tables/{name}")
            for name, e in (sec.get("playback") or {}).items():
                bad += unknown(e, PLAYBACK_ENTRY, f"paths/playback/{name}")
        if key == "generator":
            for name, rec in (sec.get("signals") or {}).items():
                if name not in ROWS:
                    bad.append(f"generator/signals: no row {name}")
                elif name.startswith("Tone"):
                    bad += unknown(rec, TONE + (["lock_fft_bin"] if name == "Tone 1" else []),
                                   f"generator/signals/{name}")
                else:
                    kind = rec.get("kind")
                    if kind not in KIND_FIELDS:
                        bad.append(f"generator/signals/{name}: no kind {kind!r}")
                        continue
                    known = SOURCE_COMMON + KIND_FIELDS[kind] + ([VARIANT[kind]] if kind in VARIANT else [])
                    bad += unknown(rec, known, f"generator/signals/{name}")
                    if isinstance(rec.get("table"), dict):
                        bad += unknown(rec["table"], ["preset", "normalize", "rate_mode", "left_out"],
                                       f"generator/signals/{name}/table")
    return bad


def strict_object(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError(f"duplicate key among {keys}")
    return dict(pairs)


def refuse_constant(name):
    raise ValueError(f"{name} is not JSON")


def main(path):
    text = open(path, encoding="utf-8").read()
    blocks = re.findall(r"```json\n(.*?)```", text, re.S)
    failed = 0
    for i, b in enumerate(blocks, 1):
        try:
            p = json.loads(b, object_pairs_hook=strict_object, parse_constant=refuse_constant)
            problems = check_preset(p)
        except ValueError as e:
            problems = [f"does not parse: {e}"]
        name = p.get("name", "") if isinstance(p, dict) else ""
        ok = not problems
        failed += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} block {i} ({name or 'no name'}): problems {len(problems)}, reference 0"
              + (": " + "; ".join(problems) if problems else ""))
    print(f"{len(blocks)} blocks, {failed} failed")
    return 1 if failed or not blocks else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
