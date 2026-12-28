"""engine/src/trigger.cpp, trig_scan's generator trigger: the next search started at tt + 1e-6, which rounds back to tt
once t reaches 2^34 frames (4.1 days of capture at 48 kHz), so that the same trigger time could be stored again until
the buffer was full and the recording trigger counted each copy; the comment pass described it. The next search now
starts at frame floor(tt) + 1, exactly as the full-buffer path already resumes: that frame lies after tt for any t,
and no trigger lies between tt and it, the period being above 2 frames. Keeps the file's line ends; refuses unless
the passage occurs once. Run from the repository root.
"""
import sys

PATH = "engine/src/trigger.cpp"
OLD = """            // The next search starts just after the trigger found, since trig_generator_next returns the first trigger
            // at or after t and would otherwise return tt again. 1e-6 frames is a choice: far below any period (a
            // tone below the Nyquist rate has a period above 2 frames) and above the rounding of t while the
            // half-unit in the last place of t stays below 1e-6, that is while t < 2^34 frames (4.1 days at 48 kHz,
            // 1.0 day at 192 kHz: the spacing of doubles at 2^34 is 2^-18 = 3.8e-6). From 2^34 frames on, tt + 1e-6
            // rounds back to tt, and the loop can store the same trigger time again until max_out is reached; the
            // scope's accept() then refuses the copies (holdoff or overlap), and the recording trigger joins them to
            // the newest record but counts each in `triggers`.
            t = tt + 1e-6;"""
NEW = """            // The next search starts after the trigger found, since trig_generator_next returns the first trigger at or
            // after t and would otherwise return tt again. It starts at frame floor(tt) + 1, as the full-buffer path
            // below resumes: that frame lies after tt for any t (floor and the sum are exact for every frame index a
            // double holds, below 2^53), and no trigger lies between tt and it, since a tone below the Nyquist rate has
            // a period above 2 frames. A step of a fixed fraction of a frame, tt + 1e-6 as before, rounds back to tt
            // once t reaches 2^34 frames (4.1 days at 48 kHz: the spacing of doubles there is 2^-18 = 3.8e-6), and the
            // loop then stored the same trigger time again until max_out was reached, each copy counted in the
            // recording trigger's `triggers`.
            t = std::floor(tt) + 1.0;"""

raw = open(PATH, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
if text.count(OLD) != 1:
    sys.exit(f"refused: the passage found {text.count(OLD)} times")
text = text.replace(OLD, NEW)
open(PATH, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print("edited", PATH)
