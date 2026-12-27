"""The notes and the page's text for commit_keep_on_trigger.py (the user's decision that a change of the trigger or the
trigger mode keeps the persistence picture), which loads EDITS from here: interfaces.md, Section 24.5; the main page's
information text on starting again (frontend/web/index.html); frontend/README.md; a note at the end of plan Section
81.4; plan Section 50.13's decision with its checks; the archive index.
"""

INTERFACES = [
    ("""The gateway sends the settings again after a scope setting that differs from the one the picture was started under
(the trigger, span, position or trigger mode chosen; not Single's arming, nor the points asked for), so that a new
trigger, span or mode starts the picture again as on an oscilloscope, while Single trace, Run and Stop alone leave it
and single traces build up one by one (plan Section 81.4); and to every engine it finds, off as well, since an engine
keeps its last setting from an earlier gateway.
""",
     """The gateway does not send the settings again after a scope command. A change of the span or the trigger position
starts the picture again within the engine's handling of that command (`live_set_scope`), since it moves the picture's
columns; a change of the trigger or the trigger mode keeps the picture, as do Single trace, Run and Stop, so that
single traces build up one by one (framework_plan.md, Sections 50.13 and 81.4). The gateway sends the settings to every
engine it finds, off as well, since an engine keeps its last setting from an earlier gateway.
"""),
]

INDEX_HTML = [
    ("""<span class="info-item">• A change of a scope setting, of the Vertical range or of the plot's size starts the picture again, as does Clear persistence.</span>""",
     """<span class="info-item">• A change of the span or the trigger position, of the Vertical range or of the plot's size starts the picture again, as does Clear persistence.</span><span class="info-item">• A change of the trigger or the trigger mode does not: the traces of the old trigger stay until they fade or Clear persistence.</span>"""),
]

FRONTEND_README = [
    ("""  channel's colour or with the spectrogram's colour map; Clear persistence starts it again, as does any change of the
  scope's settings, of the vertical range or of the plot's size (`notes/framework/interfaces.md`, Section 24).
""",
     """  channel's colour or with the spectrogram's colour map; Clear persistence starts it again, as does a change of the
  scope's span or trigger position, of the vertical range or of the plot's size, while a change of the trigger or the
  trigger mode keeps it (`notes/framework/interfaces.md`, Section 24).
"""),
]

PLAN_81_4 = [
    ("""Single traces were not taken on a live run: that needs the engine and the gateway on the sound card, which was not
asked for.

## 82.""",
     """Single traces were not taken on a live run: that needs the engine and the gateway on the sound card, which was not
asked for.

**Changed since (Section 50.13).** The user later decided that a change of the trigger or the trigger mode keeps the
picture as well: only a change of the span or the trigger position starts it again, which the engine does within the
scope's command. The gateway no longer compares the settings (`main_scope_settings_key` is gone) and no longer sends
the persistence's settings after a scope command, and the checks of the first two rows of Table 183 went with the
comparison.

## 82."""),
]

PLAN_50_13 = [
    ("""The first way removes the error. The second removes what the user sees and leaves a smaller form of the same error
while the scope runs.
""",
     r"""The first way removes the error. The second removes what the user sees and leaves a smaller form of the same error
while the scope runs.

**Decided: a change of the trigger or the trigger mode keeps the picture.** The user asked why the engine does not
start the picture again at once instead of the gateway's second command, and then decided that a change of the trigger
or the trigger mode does not start the picture again at all. A change of the span or the trigger position still does,
since it moves the picture's columns, and the engine already does it within the scope's command (`live_set_scope`).
Clear persistence, and a change of the persistence's own settings, of the plot's size or of the vertical range, still
do so through code 39. The traces of an old trigger then stay in the picture until they fade, or until Clear
persistence. With this rule the gateway has nothing left to decide after a scope command, so neither of the two ways
above is needed. `scope_set` no longer compares the settings and sends no code 39 (`main_scope_settings_key` and
`g_scope_persist_key` are gone). `main_engine_setup` now sends the persistence's settings to an engine just found in
every case, where before it left that to `scope_set` while the scope ran. interfaces.md, Section 24.5, the main page's
information text on starting again, `frontend/README.md` and a note at the end of Section 81.4 say so.

The gateway's checks, all 42 programs but `engine_link_check`, pass. They were built from main with these edits in a
folder of their own, without the optional libraries, and gave no compiler warning. `main_check` lost the five checks
of the comparison (1072 checks remain). In its reference data, scenario live, step 6 (Run with a new trigger while the
persistence is on) now expects the scope's command alone, and the tags of the persistence's settings in steps 7 and 8
are one lower, since step 6 no longer counts the tag up.
`scripts_archive/remote_persist_example/keep_on_trigger_live_check.py` runs an engine and a gateway and, with the
persistence on, stops the scope, changes one setting, arms Single and reads the picture 1.5 s later, in 6 trials per
case. Against the gateway before the change it failed five of its six checks:
after a span change the single trace was lost in 6 of 6 trials, each starting the picture twice (its generation rose
by 2); after a change of the trigger level or the trigger mode the picture was started again and the single trace lost
in 5 of 6 each; and a change of the trigger level while running started the picture again. With the change all its
checks passed. After a span change the picture held the single trace alone in 6 of 6 trials, started once (the
generation up by 1). After a change of the trigger level or the trigger mode, and with no change, it held the traces
before and the single trace in 6 of 6 trials each, with its generation unchanged. While running, a change of the
trigger level left the count rising (124 traces before, at least 127 after) with the same generation.
"""),
]

ARCHIVE_INDEX = [
    ("""which `commit_order_error.py` corrects (an error of the two commands' order, not of their timing);""",
     """which `commit_order_error.py` corrects (an error of the two commands' order, not of their timing); `commit_keep_on_trigger.py` builds and commits the user's decision that a change of the trigger or the trigger mode keeps the picture (the gateway's code, its checks and reference data, with `keep_on_trigger_notes.py`'s notes; its `export` writes main with the edits to a folder for a clean build), and `keep_on_trigger_live_check.py` checks the rule on an engine and a gateway;"""),
]

EDITS = {
    "notes/framework/interfaces.md": INTERFACES,
    "frontend/web/index.html": INDEX_HTML,
    "frontend/README.md": FRONTEND_README,
    "notes/framework/framework_plan.md": PLAN_81_4 + PLAN_50_13,
    "notes/framework/scripts_archive/README.md": ARCHIVE_INDEX,
}
