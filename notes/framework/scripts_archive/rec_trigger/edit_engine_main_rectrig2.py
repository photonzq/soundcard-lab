"""Corrections to edit_engine_main_rectrig.py: the attach of the live processing marks the generator trigger's reference stale (the offset Delta is declared after it), and the output's reopen does so too. Argument: the repository root."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "engine/apps/engine_main.cpp"
s = p.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)
rep("""        else if (rectrig.k.set && rectrig.k.s.scope.trigger.channel < live.channels) {
            if (rectrig.k.s.scope.trigger.type == TRIG_GENERATOR)
                fill_generator_reference(queue, rectrig.k.tone, delta, &rectrig.k.s.scope.trigger, &rectrig.k);
            live_set_rec_trigger(&live, &rectrig.k.s.scope.trigger, rectrig.min_gap, ++rectrig.generation);
        }""",
"""        else if (rectrig.k.set && rectrig.k.s.scope.trigger.channel < live.channels) {
            // a generator trigger takes the tone's reference and the offset again in the main loop's next pass
            if (rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) rectrig.k.tone_step = ~0ull;
            live_set_rec_trigger(&live, &rectrig.k.s.scope.trigger, rectrig.min_gap, ++rectrig.generation);
        }""")
rep("""                if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) scope.tone_step = ~0ull;
                render_close();
                if (rate != 0""",
"""                if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) scope.tone_step = ~0ull;
                if (rectrig.k.set && rectrig.k.s.scope.trigger.type == TRIG_GENERATOR) rectrig.k.tone_step = ~0ull;
                render_close();
                if (rate != 0""")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
