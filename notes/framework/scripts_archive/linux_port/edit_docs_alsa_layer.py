"""framework_plan.md Section 37.2 and 37.3 and interfaces.md Sections 27.3 and 27.4 after the ALSA layer was built
(alsa_stream.cpp, alsa_devices.cpp): lost frames counted in the position, free-running streams, the PCM's status,
buffer and period, the shared PCM's defaults, the volume of PipeWire's control, the first runs. Argument: the
repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (rel, old[:70])
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"

edit(PLAN,
     "The position is the count of frames the stream has read since it started, kept by the layer. ALSA reports a lost\n"
     "stretch as an xrun: the read fails with `-EPIPE`, the stream is prepared and started again, and the frames lost in\n"
     "between are not counted. The layer then marks the next packet as a discontinuity, and the ingest starts a new session\n"
     "(Section 4), as it does after a WASAPI discontinuity.\n",
     "The position is the count of frames since the stream started, kept by the layer, and it counts the frames that were\n"
     "lost as well as those read. The ingest does not start a new session at a discontinuity: it takes the frames missing\n"
     "from the jump of the position and fills them with zeros (Section 4, Eq. (4)), as after a WASAPI discontinuity, whose\n"
     "device position counts the lost frames too. The layer therefore lets the stream run free: its stop threshold is\n"
     "ALSA's boundary, so an input read too late is not stopped but overwrites its oldest frames, and the frames available\n"
     "then exceed the buffer. The layer skips those frames and one period more (`snd_pcm_forward`; the hardware may be\n"
     "writing the next ones), adds them to the position, and marks the next packet as a discontinuity. A stream that stops\n"
     "after all (an xrun on a plugin that ignores the stop threshold, a suspend) is prepared and started again, and the\n"
     "frames lost meanwhile are counted from the time stamps: the gap between the expected time of the next frame and the\n"
     "first frame after the restart, times the rate.\n")

edit(PLAN,
     "The time comes from the stream's time stamp. Set to the monotonic clock (`snd_pcm_sw_params_set_tstamp_type` with\n"
     "`SND_PCM_TSTAMP_TYPE_MONOTONIC`), `snd_pcm_htimestamp` returns the number $a$ of frames available to read and the time\n"
     "$t$ at which the hardware pointer last moved, when the newest of those frames had just been captured.",
     "The time comes from the stream's time stamp. Set to the monotonic clock (`snd_pcm_sw_params_set_tstamp_type` with\n"
     "`SND_PCM_TSTAMP_TYPE_MONOTONIC`), the PCM's status (`snd_pcm_status`, which reads the hardware pointer anew) gives the\n"
     "number $a$ of frames available to read and the time $t$ at which the pointer was read, when the newest of those frames\n"
     "had just been captured.")

edit(PLAN,
     "where $w$ is the count of frames written since the stream started and $d$ the delay. A render loop that keeps $q$\n"
     "frames queued writes whenever $d < q$; an xrun on output (`-EPIPE` on writing) means the device ran dry, and the frames\n"
     "it played as silence are skipped in the generator's time line (`output_skip`), as on WASAPI.\n",
     "where $w$ is the count of frames written since the stream started and $d$ the delay, both from the same status. A\n"
     "render loop that keeps $q$ frames queued writes whenever $d < q$. The output runs free as well, and ALSA silences\n"
     "each part of the buffer once it has played (the silence size is the boundary): an output that runs dry plays zeros,\n"
     "not old frames, and its delay falls below zero. The play position of Eq. (119) then runs ahead of $w$, and the loop\n"
     "records the frames played as silence in the generator's time line (`output_skip`) and moves the write position on by\n"
     "as many, as on WASAPI. A stream that stops after all is filled and started again, the frames it would have played\n"
     "meanwhile skipped by time.\n\n"
     "The buffer and period follow the engine's settings. Event-driven, the period is `--buffer-ms` (10 ms by default) and\n"
     "the buffer four periods for an input and three for an output; the render loop keeps the output's buffer full and\n"
     "wakes when a period has played. Timer-driven, the buffer is `--buffer-ms` (200 ms by default), the period a quarter of\n"
     "it and at most 10 ms, and the loops sleep the poll interval (2 ms by default); the output keeps `--queue-ms` queued.\n"
     "The shared PCM is opened in 32-bit float at 48 kHz, PipeWire's default clock rate, with two channels, unless the\n"
     "stream asks for others; PipeWire converts to its own.\n")

edit(PLAN,
     "Both times are taken on `CLOCK_MONOTONIC`, converted to 100 ns, so the time rule's tolerances keep their meaning. The\n"
     "tolerances were tuned on WASAPI's positions (Table 73) and are checked again on ALSA's.\n",
     "Both times are taken on `CLOCK_MONOTONIC`, converted to 100 ns, so the time rule's tolerances keep their meaning. The\n"
     "tolerances were tuned on WASAPI's positions (Table 73) and are checked again on ALSA's.\n\n"
     "The first runs on the Linux machine opened both streams in all four modes, exclusive and shared, event-driven and\n"
     "timer-driven, for 4 to 6 s each; both threads ran at real-time priority 80, the engine logged no gap, repeated packet\n"
     "or time mismatch, and `SIGINT` stopped it with every mapping but the directory removed. The card's PCM offers\n"
     "`S32_LE`, and ALSA reports 32 significant bits for it under both the standard subformat and `MSBITS_MAX`, refusing\n"
     "`MSBITS_24`, although its codec lists 16, 20 and 24 bits (`/proc/asound/card0/codec#0`;\n"
     "`scripts_archive/linux_port/alsa_subformat_probe.c`). The engine labels the stream int32 as ALSA reports it; the\n"
     "samples convert to the same values either way.\n")

edit(PLAN,
     "7. **The volume.** The user chose to watch the volume on Linux as on Windows (Section 29.1): ALSA's mixer gives the\n",
     "7. **The volume.** The user chose to watch the volume on Linux as on Windows (Section 29.1): ALSA's mixer gives the\n")
p = root / PLAN
s = p.read_text(encoding="utf-8")
i = s.index("7. **The volume.** The user chose to watch the volume on Linux")
j = s.index("\n\n", i)
old_item = s[i:j]
new_item = (old_item + " A card's mixer gives its level in dB; PipeWire's control\n"
            "   plugin gives none, and its value is the cube root of the linear gain under the plugin's default volume method\n"
            "   (`ctl_pipewire.c`, `VOLUME_METHOD_CUBIC`, PipeWire 1.0.5), so the level is $L = 60 \\log_{10} v$ dB, where $v$\n"
            "   is the control's value over its range: the slider at $v = 0.40$ is $60 \\log_{10} 0.40 = -23.9$ dB.")
s = s[:i] + new_item + s[j:]
p.write_text(s, encoding="utf-8", newline="\n")

edit(IFACE,
     "The device list holds each card's PCM devices per direction, with `exclusive_formats` the formats its hardware accepts\n"
     "and `mix_rate` and `mix_channels` zero, and PipeWire's default once per direction, with PipeWire's rate and channels.\n"
     "Shared mode takes `default` only; a card's identifier with shared mode is refused.\n",
     "The device list holds first `default` once per direction, named \"Default input\" or \"Default output\" (with\n"
     "\"(PipeWire)\" when ALSA's configuration describes it so), `is_default` 1, and the rate and channels the engine asks\n"
     "of it (48 kHz, 2 channels, float32), and then each card's PCM devices of the direction, named \"<card>, <PCM>\" (for\n"
     "example \"HDA Intel PCH, ALC283 Analog\"), with `exclusive_formats` the formats its hardware accepts (0 while another\n"
     "program holds the card) and `mix_rate` and `mix_channels` zero. Shared mode takes `default` only; a card's identifier\n"
     "with shared mode is refused, and so is `default` with exclusive mode. With no identifier, exclusive mode opens the\n"
     "first card's PCM of the direction. A card that PipeWire holds cannot be opened exclusively: the open fails with a\n"
     "message saying so (Section 37.1 of the plan).\n")

edit(IFACE,
     "  `volume_hardware` 0. `volume_db` is the mixer's level in dB and `volume_scalar` the control's value over its range.\n",
     "  `volume_hardware` 0. `volume_db` is the mixer's level in dB and `volume_scalar` the control's value over its range.\n"
     "  PipeWire's control gives no dB: its value is the cube root of the linear gain (the plugin's default volume\n"
     "  method), so `volume_db` is $60 \\log_{10}$ of `volume_scalar`, and −360 dB at zero. A card's element without dB\n"
     "  information leaves the volume unknown.\n"
     "- `buffer_frames` is the PCM's buffer and `period_100ns` its period: event-driven, a period of `--buffer-ms` (10 ms by\n"
     "  default) and a buffer of four periods for an input and three for an output; timer-driven, a buffer of `--buffer-ms`\n"
     "  (200 ms by default) and a period of a quarter of it, at most 10 ms.\n")
print("ok")

# The source of the cubic volume as a reference of the plan, [LX1], cited in Section 37.3, item 7.
edit(PLAN, "(`ctl_pipewire.c`, `VOLUME_METHOD_CUBIC`, PipeWire 1.0.5)",
     "(`ctl_pipewire.c`, `volume_from_linear` and `volume_to_linear` with `VOLUME_METHOD_CUBIC`, PipeWire 1.0.5 [LX1])")
p = root / PLAN
s = p.read_text(encoding="utf-8").rstrip("\n")
s += ("\n- [LX1] PipeWire, tag 1.0.5, `pipewire-alsa/alsa-plugins/ctl_pipewire.c`: `DEFAULT_VOLUME_METHOD` \"cubic\",\n"
      "  `volume_from_linear` (`cbrtf`, then scaled to 0 to `VOLUME_MAX` = 0x10000) and `volume_to_linear` (cubed); no dB\n"
      "  or TLV callback. https://github.com/PipeWire/pipewire/blob/1.0.5/pipewire-alsa/alsa-plugins/ctl_pipewire.c\n")
p.write_text(s, encoding="utf-8", newline="\n")
print("reference added")
# The item was then rewrapped to the plan's line width (textwrap, 117 columns, three spaces of indent).
# And the step g = v^3, L = 20 log10 g = 60 log10 v written out in the same item.
