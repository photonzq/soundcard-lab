"""command_checks.cpp: checks of the source slots' phase references (gen_commands_source_reference; interfaces.md,
Section 8.9): a square wave's reference published with its step and its phase at index0, a multitone (a table, no
phase) refused, an empty slot refused. Argument: the root of the work tree.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "engine_diagnostics" / "command_checks.cpp"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
anchor = """    check("tone reference after the switch-off (0 = not playing)", gen_commands_tone_reference(&q, 0, &i0, &p0, &st),
          0, 0);
"""
block = """
    // The source slots' phase references, which the preview's phase trigger reads (interfaces.md, Section 8.9): a
    // waveform source keeps a phase, a table (the multitone) does not, an empty slot has none.
    SourceRequest sq = w;  // the square wave of 1 kHz above
    check("square on source 5 posted (1 = yes)", post_source(&q, &staging, 5, sq, nullptr), 1, 0);
    render_blocks(&q, &g, &n, 1, &x);
    check("source reference published for a waveform (1 = yes)", gen_commands_source_reference(&q, 5, &i0, &p0, &st), 1,
          0);
    check("source reference: step of 1 kHz", static_cast<double>(st), static_cast<double>(nco_step(1000.0, fs)), 0);
    check("source reference: phase at index0 equals the source's",
          static_cast<double>(p0 - gen_tone_phase(&g, q.slot_source[5], i0)), 0, 0);
    check("source reference: phase 2400 frames on equals the source's",
          static_cast<double>(p0 + 2400 * st - gen_tone_phase(&g, q.slot_source[5], i0 + 2400)), 0, 0);
    SourceRequest mt = {};
    mt.kind = SRK_MULTITONE;
    mt.sub = PHASES_SCHROEDER;
    mt.channel_mask = 1;
    mt.period = 4096;
    mt.n_tones = 2;
    mt.seed = 1;
    mt.tone_freq[0] = 1000.0;
    mt.tone_freq[1] = 3000.0;
    mt.tone_amp[0] = mt.tone_amp[1] = 0.1;
    if (post_source(&q, &staging, 6, mt, nullptr)) {
        render_blocks(&q, &g, &n, 1, &x);
        check("no source reference for a table (0 = none)", gen_commands_source_reference(&q, 6, &i0, &p0, &st), 0, 0);
    } else {
        check("the multitone for the reference check was built (1 = yes)", 0, 1, 0);
    }
    check("no source reference for an empty slot (0 = none)", gen_commands_source_reference(&q, 7, &i0, &p0, &st), 0, 0);
    check("no source reference past the slots (0 = none)", gen_commands_source_reference(&q, 8, &i0, &p0, &st), 0, 0);
    GenCommand soff = {GC_SOURCE_OFF, 5};
    gen_commands_post(&q, &soff);
    gen_commands_post(&q, &(soff = {GC_SOURCE_OFF, 6}));
    render_blocks(&q, &g, &n, 1, &x);
    check("source reference after the switch-off (0 = not playing)", gen_commands_source_reference(&q, 5, &i0, &p0, &st),
          0, 0);
"""
if s.count(anchor) != 1:
    sys.exit("anchor not found once")
s = s.replace(anchor, anchor + block)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("command_checks.cpp: source reference checks added")
