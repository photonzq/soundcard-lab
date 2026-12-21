"""loopback_page_check.py: the loop's gain at 1 kHz counts as right from --min-loop-gain (default -40 dB) up, as the
user asked after the run at 07cef767 read -37.1 dB on the E2x2's loop (its gains set on the front panel change between
runs), in place of -20.4 dB within 1 dB; the FRA's gain near 1 kHz must still agree with the tone's on input 1 within
1 dB. Anchored edits; each anchor must occur once. Run from the repository's root."""
from pathlib import Path

P = Path("frontend/checks/loopback_page_check.py")
EDITS = [
    ("        [--loop-gain -20.4] [--shared]\n",
     "        [--min-loop-gain -40] [--shared]\n"),
    ("        off_rms, _ = await levels(page)\n",
     "        off_rms, _ = await levels(page)\n"
     "        tone_gain_1k = None  # input 1's loop gain with the 1 kHz tone, for the FRA's below\n"),
    ("                if k == 0:\n"
     "                    check(f\"1 kHz: input {c + 1}'s loop gain (dB)\", gains[c], args.loop_gain, 1.0)\n",
     "                if k == 0:\n"
     "                    # the interface's gains are set by hand and change between runs: any loop from\n"
     "                    # --min-loop-gain up will do (the user's limit, -40 dB)\n"
     "                    check_at_least(f\"1 kHz: input {c + 1}'s loop gain (dB)\", gains[c], args.min_loop_gain)\n"
     "                    if c == 0:\n"
     "                        tone_gain_1k = gains[c]\n"),
    ("        check(f\"FRA: the loop's gain near 1 kHz ({fr[g1k]:.0f} Hz, dB)\", gain[g1k], args.loop_gain, 1.0)\n",
     "        check_at_least(f\"FRA: the loop's gain near 1 kHz ({fr[g1k]:.0f} Hz, dB)\", gain[g1k], args.min_loop_gain)\n"
     "        if tone_gain_1k is not None:\n"
     "            check(f\"FRA: the loop's gain near 1 kHz against the 1 kHz tone's on input 1 (dB)\", gain[g1k],\n"
     "                  tone_gain_1k, 1.0)\n"),
    ("    ap.add_argument(\"--loop-gain\", type=float, default=-20.4, help=\"the cabled loop's gain at 1 kHz (dB)\")\n",
     "    ap.add_argument(\"--min-loop-gain\", type=float, default=-40.0,\n"
     "                    help=\"the smallest gain at 1 kHz that counts as the cabled loop (dB)\")\n"),
]
s = P.read_text(encoding="utf-8")
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:70]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print("loopback_page_check.py patched")
