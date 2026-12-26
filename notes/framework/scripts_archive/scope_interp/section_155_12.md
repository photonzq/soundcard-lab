### 155.12 The live checks on the computer's own speakers and microphone

The live checks that Section 155.11 left out ran after the merge, as the user asked once the computer was free. They
used the engine and the gateway of the Windows package at 6c52921b, which holds the merge 8af7daad, on the built-in
speakers and microphone, each check on ports of its own (their output is kept in the git-ignored
`research_records/scope_interp/local/`):

- `engine_results_check.py`: all 33 checks pass. A 10 ms trace comes as its 480 frames and 20 beyond each end, 520
  values a channel, equal to the ring's frames; a 1 s trace comes as minimum-maximum pairs; the tones through the room
  read as before.
- `end_to_end_check.py`: all 41 checks pass through the gateway, the scope's 480 values of a 10 ms span among them, with
  no gap and no refused packet in the input's counters.
- `meters_page_render_check.py`, which plays nothing: all 36 checks pass, the readings named True by the default method.
- `meters_live_check.py`: its first run failed two checks. It looked up the CSV's row `peak (FS)`, which the table names
  `true peak (FS)` while the peaks are read between the samples; the check now reads the row under the name of the
  method in force and checks that name (`scope_interp/edit_meters_live_check_csv.py`). And $L_\mathrm{AFmax}$ after the
  tone lay 0.0045 dB below the tone's median $L_\mathrm{AF}$ of its step 2. Its step 3 switches the meters off and on,
  which starts the bank and its largest levels afresh (`interfaces.md` Section 19.3), while the tone at the microphone
  drifts by tenths of a decibel; setting the peak method starts only the peak, maximum and minimum holds again
  (`meters_set_peaks`), not the largest levels. The second run passed every check.
- Three failures have nothing to do with this work. `all_pages_render_check.py` (11 checks) and `page_render_check.py`
  (1) count ten page links in the header, which now holds eleven; and `preset_live_check.py` expects the pattern `*` to
  find more than one input, while this computer has one input now.

Not measured: the meters' cost in the engine, which Table 371 puts at 24 multiplies a frame per channel with four points
a frame.
