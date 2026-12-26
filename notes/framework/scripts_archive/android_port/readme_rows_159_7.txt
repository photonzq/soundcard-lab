| `android_port/section159_7.md` | The text of plan Section 159.7 (the app around the engine: Start, Stop and a console, kept running by a foreground service, not a toast) as inserted. | Plan |
| `android_port/references159_7.md` | The references [AD35] to [AD39] of Section 159.7, as inserted after [AD34]. | Plan |
| `android_port/insert_subsection159.py` | Inserts a subsection of Section 159 at that section's end, before the next section's heading, and its [AD] references after the last one, refusing if the subsection exists or holds a numbered item, or if the plan's last [AD] label is not the one given; used from 159.7 on. | Reusable |
| `android_port/add_readme_rows.py` | Adds the rows of a text file to this README right after a given row, refusing if that row is not there exactly once or the rows are there already; used from 159.7 on. | Reusable |
| `android_port/readme_rows_159_7.txt` | These rows, as `add_readme_rows.py` added them. | Historical |
