"""How commit_ch05.py was made from commit_ch21.py: the docstring, the paths, the row after which the index's rows go,
the rows and the message replaced. Run from standard input in this folder; kept as the record. (commit_ch05.py was
then given this script and its row as well.)
Usage: python make_commit_ch05.py, in notes/framework/scripts_archive/manual_chapters.
"""
src = open("commit_ch21.py", encoding="utf-8").read()
pairs = [
    ('"""The commit of the manual\'s Chapter 21 (distortion and noise) with its bibliography entries, its rows in the '
     'source\nmap, the script behind its table of floors and its rows in the archive\'s index. '
     'Through a temporary index '
     '(main\'s tree\nwith these paths alone replaced); main moves only if no other commit came first. The bibliography '
     'and the source map\nare committed as the working files only if these hold HEAD\'s text with additions at the end '
     'and nothing else.',
     '"""The commit of the manual\'s Chapter 5 (the main page) with its rows in the source map and its row in the '
     'archive\'s\nindex. Through a temporary index (main\'s tree with these paths alone replaced); '
     'main moves only if no '
     'other commit\ncame first. The source map is committed as the working file only if it holds HEAD\'s text with '
     'additions at the end\nand nothing else.'),
    ("commit_ch21.py\n\"\"\"", "commit_ch05.py\n\"\"\""),
    ('    "notes/manual/ch21_distortion_noise.md",\n'
     '    "notes/framework/scripts_archive/manual_chapters/ch21_floor_hft144d.py",\n'
     '    "notes/framework/scripts_archive/manual_chapters/commit_ch21.py",\n]\n'
     'APPENDED = ["notes/manual/references.bib", "notes/manual/source_map.md"]',
     '    "notes/manual/ch05_main_page.md",\n'
     '    "notes/framework/scripts_archive/manual_chapters/commit_ch05.py",\n]\n'
     'APPENDED = ["notes/manual/source_map.md"]'),
    ('ROW_AFTER = "| `manual_chapters/commit_ch19.py` |"', 'ROW_AFTER = "| `manual_chapters/commit_ch21.py` |"'),
]
for old, new in pairs:
    assert src.count(old) == 1, old[:60]
    src = src.replace(old, new)
start = src.index("ROWS = (")
end = src.index("MESSAGE = (")
src = src[:start] + (
    'ROWS = (\n'
    '    "| `manual_chapters/commit_ch05.py` | The commit: Chapter 5, the main page, its source-map rows and this '
    'row, "\n'
    '    "through a temporary index. | Historical |\\n"\n'
    ')\n\n') + src[end:]
start = src.index("MESSAGE = (")
end = src.index("\n\n\ndef edit_index")
src = src[:start] + (
    'MESSAGE = (\n'
    '    "Manual: Chapter 5, the main page (its plots and panels, the scope with its trigger, average and persistence, '
    'the "\n'
    '    "spectrum with its averages, cross-spectrum, band power, octave bands and background, the spectrogram, the "\n'
    '    "measurements, the tone and the sources, the input and output panels with platform notes, measurements step '
    'by "\n'
    '    "step and what spoils them), with its source-map rows"\n'
    ')') + src[end:]
src = src.replace('"`manual_chapters/commit_ch21.py`" in text', '"`manual_chapters/commit_ch05.py`" in text')
src = src.replace('"the row of commit_ch19.py is not as expected"', '"the row of commit_ch21.py is not as expected"')
open("commit_ch05.py", "w", encoding="utf-8", newline="\n").write(src)
print([s for s in src.split("\n") if len(s) > 120] or "no long lines")
