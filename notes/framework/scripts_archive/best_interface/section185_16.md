### 185.16 The active channels are kept by each browser, not with the pick: three ways

The user asked whether the global channel selection is saved too, and whether it should be. It is not saved with the
interface picked last, and the host does not keep it at all; each browser does.

- The Settings dialog's Active checkboxes set a table of active channels for each device, by its name as a preset
  names it. The gateway holds the table (`active_channels` in its store, `gateway/src/correlation.cpp`), every page
  honours it (Sections 145.10 to 145.13), and a device the table does not name has every channel active.
- A gateway holds no table when it starts. Each browser keeps the last table it saw (its storage's
  `scm-active-channels`, `keepActive` in `frontend/web/settings.js`, by the rule of the kept forms of Section 86.14)
  and sends it to a gateway that holds none, once for each connection.
- After a restart, therefore, the selection comes back only when a page connects, from whichever browser connects
  first. Until then every channel is active, which matters for what runs without a page, such as a recording that the
  recorder or the REST interface starts. Another browser, or the phone, brings its own table or none.
- The kept pick of 185.13 leaves the active channels out (`pick_text` removes them). A preset's active channels are
  applied only when the device open matches the preset's device by name (`load_active` in `gateway/src/preset.cpp`),
  so a kept list can never reach another device.

Three ways, as cases; none is chosen here.

- *K1, as now.* Each browser keeps the table and gives it to a gateway that holds none.
- *K2, the kept pick holds its devices' active channels.* The pick keeps its `active` field, and `load_active` applies
  it after the reopening at start: a one-line change. The gateway then holds a table that names only the kept devices,
  so a page that connects takes that table into its browser's storage instead of sending its own (`keepActive` sends
  only while the gateway holds none), and the browser's lists for other devices are replaced.
- *K3, the gateway keeps its whole table on the host.* The table goes to the data folder beside the kept pick, as
  `settings/active_channels.json`, at each change, and the gateway reads it at start. A browser's table is sent only
  while the host holds none, so the first start after the change takes it from the browser once. The selection then
  survives a restart without a page and is the same in every browser, and the kept device finds its own channels by
  name. It changes the rule of the kept forms (Section 86.14) for this one form.
