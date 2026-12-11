"""frontend/scm_client on Linux (framework plan, Section 37.5; interfaces.md, Section 27.1): mappings opened in
/dev/shm, the directory /scm-<uid>-engine, and libshm_access.so from the Linux presets' build trees. Argument: the
repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "frontend" / "scm_client"


def edit(name, old, new):
    p = root / name
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (name, old[:60])
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


edit("shm.py",
     '"""Named shared-memory mappings of the engine, opened read-write by name, with NumPy views and raw addresses for the\n'
     'atomic operations of atomics.py."""\nimport ctypes\n',
     '"""Named shared-memory mappings of the engine, opened read-write by name, with NumPy views and raw addresses for the\n'
     'atomic operations of atomics.py. On Windows a mapping is a named file mapping (Local\\\\scm-...); on Linux a POSIX\n'
     'shared-memory object in /dev/shm (/scm-<uid>-..., interfaces.md, Section 27.1), which a client never removes."""\n'
     'import ctypes\nimport os\n')
edit("shm.py",
     "        self._shm = _SharedMemory(name=name, create=False, track=False)\n",
     "        # On POSIX, SharedMemory adds the leading slash itself.\n"
     "        self._shm = _SharedMemory(name=name if os.name == \"nt\" else name.lstrip(\"/\"), create=False, track=False)\n")

edit("engine.py",
     'DIRECTORY_NAME = "Local\\\\scm-engine"\n',
     '# The directory mapping\'s fixed name (interfaces.md, Sections 3 and 27.1).\n'
     'DIRECTORY_NAME = "Local\\\\scm-engine" if os.name == "nt" else f"/scm-{os.getuid()}-engine"\n')

edit("atomics.py",
     '"""Atomic loads, stores, fetch-and-add and compare-and-swap on shared memory, through the engine\'s helper library\n'
     '(shm_access.dll, notes/framework/interfaces.md, Section 7), which Python cannot do on its own.\n\n'
     'The library is looked for in the folder named by the environment variable SCM_ENGINE_BIN, then in the engine\'s build\n'
     'trees under %LOCALAPPDATA%\\\\soundcard-engine-build."""\n',
     '"""Atomic loads, stores, fetch-and-add and compare-and-swap on shared memory, through the engine\'s helper library\n'
     '(shm_access.dll on Windows, libshm_access.so on Linux; notes/framework/interfaces.md, Section 7), which Python cannot\n'
     'do on its own.\n\n'
     'The library is looked for in the folder named by the environment variable SCM_ENGINE_BIN, then in the engine\'s build\n'
     'trees: %LOCALAPPDATA%\\\\soundcard-engine-build on Windows, ~/soundcard-engine-build on Linux."""\n')
edit("atomics.py",
     """def _candidates():
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        yield Path(env) / "shm_access.dll"
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
    for name in ("msvc-release", "msvc-debug", "msvc-asan"):
        yield root / name / "shm_access.dll"
""",
     """LIBRARY = "shm_access.dll" if os.name == "nt" else "libshm_access.so"


def _candidates():
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        yield Path(env) / LIBRARY
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
        presets = ("msvc-release", "msvc-debug", "msvc-asan")
    else:
        root = Path.home() / "soundcard-engine-build"
        presets = ("linux-release", "linux-debug", "linux-tsan")
    for name in presets:
        yield root / name / LIBRARY
""")
edit("atomics.py",
     '    raise FileNotFoundError("shm_access.dll not found; build the engine or set SCM_ENGINE_BIN")\n',
     '    raise FileNotFoundError(f"{LIBRARY} not found; build the engine or set SCM_ENGINE_BIN")\n')
print("ok")

# Added later: shm.py falls back, on Python before 3.13 (no `track` argument), to attaching and then unregistering the
# mapping from multiprocessing's resource tracker, which would otherwise remove the engine's object at exit. And
# engine/README.md says the checks ran with Python 3.14 and the distribution's 3.12 is untried (edit_readme_linux_build.py
# wrote the section).
