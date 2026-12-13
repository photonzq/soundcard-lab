"""Copies the one-off edit and debug scripts of the front-end work from a scratch folder into this folder, with the
absolute paths made relative: the repository's own path becomes the repository root (the scripts are run from it),
and the scratch folder's path is dropped (its files are then looked for in the current folder).

    python notes/framework/scripts_archive/frontend_edits/copy_scratch_scripts.py <scratch folder>"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
NAMES = ["debug_gateway.py", "debug_hold.py", "edit_91.py", "edit_app.py", "edit_appjs_plot.py", "edit_crossing.py",
         "edit_gateway_single.py", "edit_gateway_stale.py", "edit_index.py", "edit_interfaces3.py",
         "edit_interfaces_generator.py", "edit_layout.py", "edit_pagecheck2.py", "edit_pagecheck3.py",
         "edit_processing.py", "edit_readme3.py", "edit_readme_generator.py", "edit_results_check.py", "edit_sender.py",
         "vsbuild.cmd", "render_record_panel.py", "edit_docs_record.py",
         "render_files_page.py", "edit_docs_files.py",
         "edit_recordings_limits.py", "edit_gateway_record_limits.py", "edit_pages_record_limits.py",
         "edit_docs_record_limits.py", "edit_checks_record_limits.py",
         "edit_docs_ring_correction.py", "edit_docs_zoom.py", "edit_docs_zoom_decisions.py",
         "zoom_code.js", "edit_icon_font_zoom.py", "fix_style_join.py", "edit_plot_zoom_pages.py", "edit_fra_zoom.py",
         "edit_style_zoom_caption.py", "edit_fra_impulse_columns.py", "edit_filters_zoom.py", "edit_genfilter_zoom.py",
         "edit_plot_zoom_peers.py", "edit_impedance_zoom.py", "edit_calibration_zoom.py", "edit_sweeps_zoom.py",
         "edit_docs_zoom_built.py", "edit_archive_zoom_rows.py",
         "edit_plot_zoom_y2.py", "edit_main_zoom.py", "edit_meters_strip_zoom.py", "edit_plot_zoom_section.py",
         "edit_lockin_zoom.py", "edit_zoom_check_copies.py", "render_streams_sections.py", "edit_docs_zoom_streams.py",
         "edit_archive_zoom_streams_rows.py", "edit_docs_zoom_scope_design.py", "edit_scope_spectrum_zoom.py",
         "render_scope_section.py", "edit_docs_zoom_scope_built.py"]


def variants(path):
    """The spellings of a folder path that occur in the scripts: backslashes or slashes, with a trailing separator."""
    p = str(path)
    out = []
    for sep in ("\\", "/"):
        q = p.replace("\\", sep).replace("/", sep)
        out += [q + sep, q]
    return out


def main():
    scratch = pathlib.Path(sys.argv[1]).resolve()
    rules = [(v, "") for v in variants(scratch)] + [(v, "") for v in variants(REPO)]
    for name in NAMES:
        src = scratch / name
        if not src.is_file():
            print(f"missing: {name}")
            continue
        text = src.read_text(encoding="utf-8")
        for old, new in rules:
            text = text.replace(old, new)
        (HERE / name).write_text(text, encoding="utf-8")
        print(f"copied {name}")


if __name__ == "__main__":
    main()
