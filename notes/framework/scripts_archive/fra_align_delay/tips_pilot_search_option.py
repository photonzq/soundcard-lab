"""fra-align-help: the pilot searched over the streams' buffering plus 0.5 s again, more with the engine's start option
--pilot-search-s (framework_plan.md, Section 89.9). Then, from the repository's root,
    python notes/framework/scripts_archive/frontend_edits/info_tips_apply.py . notes/framework/scripts_archive/frontend_edits/info_tips_texts_fra.py --only fra-align-help
Run from the repository's root."""
import pathlib

p = pathlib.Path("notes/framework/scripts_archive/frontend_edits/info_tips_texts_fra.py")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
old = ("by cross-correlation with the burst as played, searched over the streams' buffering plus 2 s, as far as the input's "
       "buffer holds it.")
new = ("by cross-correlation with the burst as played, searched over the streams' buffering plus 0.5 s; the engine's start "
       "option --pilot-search-s widens that for a longer path, such as through a wireless link, as far as the input's "
       "buffer holds it.")
if s.count(old) != 1:
    raise SystemExit("the tip's sentence not found once")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tip source edited")
