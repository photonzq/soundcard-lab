# Builds without warnings

The engine, its diagnostics and the gateway build without a warning with MSVC (`/W4`) and gcc 13 (`-Wall -Wextra`);
BUILDING.md, "Notes for a build server", says so. `fix_warnings.py` made the edits, run from the repository's root:
MSVC's C4723 (a complex division by zero in `gateway/src/filter_design.cpp`, now `over_zero`, which gives NumPy's
infinities and NaNs without dividing; `filter_check` compares four cases and a negative zero divisor with NumPy) and
C4456; gcc's format truncations (names checked for their room in the state record, PipeWire descriptions cut at a
character's start to leave a sentence its room), `memset` of structs with atomics, two buffers gcc could not see filled,
three helpers nothing called, enum and integer in one conditional, and the check programs' partial aggregates.
