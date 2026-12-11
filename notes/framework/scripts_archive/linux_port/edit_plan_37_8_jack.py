"""framework_plan.md Section 37.8, after the jack was probed again: the plug is detected, the machine's front jack is a
headset jack whose microphone pin the BIOS leaves undeclared, and the driver option that may declare it. Argument: the
repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

old = """**The headset's microphone is not recorded.** The jack's analog pins (0x18, 0x19, 0x1a) are marked not connected
(`[N/A]`, `Pin Default 0x411111f0`), and the analog converter (0x08) and its mixer (0x23) are muted. With the headset
in, the engine records the internal digital microphone, or, if the machine has none, what its data line gives. Using
the headset's microphone needs the jack's pin assigned again on that machine (a pin override such as
`hdajackretask`'s, or a model option of the HD-Audio driver), a change of the system that is the user's to make."""
new = """**The headset's microphone is not recorded.** The jack's analog pins (0x18, 0x19, 0x1a) are marked not connected
(`[N/A]`, `Pin Default 0x411111f0`), and the analog converter (0x08) and its mixer (0x23) are muted. Probed again with
the headset reseated, the plug is detected (`Front Headphone Jack` on), so the contact is sound. The machine is an
Intel NUC7i7BNH (codec subsystem 0x8086:0x2068), whose product briefs list a front headphone and microphone jack and
front dual-array microphones [LX2]. Its BIOS declares only the jack's headphone output (pin 0x21, `[Jack] HP Out at Ext
Front`) and the front digital microphones (pin 0x12), and the driver's own setup lists one input, `Mic=0x12`. So with
the headset in, the engine records the front microphones. The kernel declares the headset pin and switches the combo
jack's mode for later NUCs that have the same omission, the NUC 8 Rugged and the NUC 10 [LX3], but has no entry for this
board; the HD-Audio driver's `alc283-headset` model declares a headset microphone pin on this codec [LX4], set by the
module option `snd-hda-intel model=alc283-headset` and a restart. That is a change of the system, the user's to make."""
if s.count(old) != 1:
    sys.exit("the headset paragraph not found once")
s = s.replace(old, new)

refs = """
- [LX2] Intel NUC7i7BNH product briefs, front-panel audio: https://colfax-intl.com/downloads/nuc7i7bnh-brief.pdf and
  https://simplynuc.com/wp-content/uploads/2018/02/SimplyNUCProductBrief-NUC7i7BNH.pdf; the board's specification:
  https://www.intel.com/content/dam/support/us/en/documents/boardsandkits/NUC7i5BN_NUC7i7BN_TechProdSpec.pdf
- [LX3] ALSA: hda/realtek, the pin default of the Intel NUC 8 Rugged and the NUC 10's headset jack:
  https://lore.kernel.org/lkml/s5hpn82anah.wl-tiwai@suse.de/T/ and
  https://lore.kernel.org/lkml/20200807080514.15293-1-kai.heng.feng@canonical.com/
- [LX4] HD-Audio codec-specific models, ALC283 (`alc283-headset`, `alc283-sense-combo`):
  https://docs.kernel.org/5.10/sound/hd-audio/models.html
"""
anchor = "/blob/1.0.5/pipewire-alsa/alsa-plugins/ctl_pipewire.c\n"
if s.count(anchor) != 1 or not s.endswith(anchor):
    sys.exit("the LX1 reference is not the last entry")
s = s + refs.lstrip("\n")
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: Section 37.8 and references LX2-LX4")
