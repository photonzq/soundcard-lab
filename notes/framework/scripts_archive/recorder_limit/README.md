# A file that reaches its file system's limit

framework_plan.md, Section 41.6, and interfaces.md, Section 15.5, "A write that fails".

| Script | What it does |
|---|---|
| `limit_check.py` | Live, on the Linux test machine (starts the engine and the gateway, plays the 997 Hz tone): one recorder whose files are limited to 8 000 003 bytes (RLIMIT_FSIZE with SIGXFSZ ignored, so that a write past it fails with EFBIG as on FAT32) and one without a limit; checks the limited recorder's end, files, sidecars and export, the other recorder's completion, and the engine and the gateway. Deletes its recordings. Arguments: `--limit-bytes`, `--seconds`, `--port` |
| `rec_limit_fix.py` | The edit of `gateway/recorder/recorder_core.cpp`: after a failed write the sample file is cut back to its whole frames and the sidecar counts exactly those |
| `rec_limit_docs.py` | The edits of interfaces.md Section 15.5 and framework_plan.md Section 41.6 |
