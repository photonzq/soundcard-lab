# A file that reaches its file system's limit

framework_plan.md, Section 41.6, and interfaces.md, Section 15.5, "A write that fails".

| Script | What it does |
|---|---|
| `limit_check.py` | Live, on the Linux test machine (starts the engine and the gateway, plays the 997 Hz tone): one recorder whose files are limited to 8 000 003 bytes (RLIMIT_FSIZE with SIGXFSZ ignored, so that a write past it fails with EFBIG as on FAT32) and one without a limit; checks the limited recorder's end, files, sidecars and export, the other recorder's completion, and the engine and the gateway. Deletes its recordings. Arguments: `--limit-bytes`, `--seconds`, `--port` |
| `rec_limit_fix.py` | The edit of `gateway/recorder/recorder_core.cpp`: after a failed write the sample file is cut back to its whole frames and the sidecar counts exactly those |
| `rec_limit_docs.py` | The edits of interfaces.md Section 15.5 and framework_plan.md Section 41.6 |
| `file_limit_live_check.py` | Live, through a running engine and gateway: the Record estimate's file-size limit for a FAT folder and one without a limit, and a 3.5 h recording on the FAT folder refused with no folder made; starts no recording. Arguments: `--port`, `--fat-dir`, `--plain-dir`, `--fs-name` |
| `file_limit_patch.py` | The edits of `gateway/src/record.cpp` (the folder's file-size limit, the state's fields, the refusal) and `frontend/web/record.js` (the third estimate line, the bubble) |
| `file_limit_docs.py` | The edits of interfaces.md (the `record` estimate's fields, Section 15.5's file-size paragraph) and plan Section 41.6 |
| `time_live_check.py` | Live, on either system (starts the engine in shared mode, records the input and the output for 130 s with the recorder, deletes them): the sidecar's `time`, its anchors, the first frame's time against a line through every packet and against `started_utc`. Environment: `SCM_ENGINE_BIN`, `SCM_RECORDER_BIN` |
| `rec_time_patch.py` | The edits of `gateway/recorder/recorder_core.{h,cpp}` and `recorder_main.cpp`: the anchors, the synchronization, the first frame's time, the sidecar's `time` |
| `rec_time_docs.py` | The edits of interfaces.md Section 15.5 ("Its absolute time"), the recording guide's Section 11 and plan Section 41.7 |
