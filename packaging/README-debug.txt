soundcardlab: debug files

These files hold the debug information of the programs of the package with the same name and version, which the package
itself does not carry. They fit that build alone: programs built again, even from the same sources, need their own.

A crash report, which the engine, the gateway and the recorder write on their error output (and the launcher into its
log), gives each frame of the stack as a module and an offset in it, for example

    bin/engine(+0x5a3f2) [0x55d0c3a5f3f2]       on Linux
    engine.exe+0x5a3f2                          on Windows

Linux: addr2line gives the function, its file and its line, and the functions inlined there:

    addr2line -f -C -i -e bin/engine.debug 0x5a3f2

readelf -n prints the same build ID for a program and for its .debug file. In the debug information the source folder
reads /src, the build folder /build and the home folder ~; gdb finds the sources after
"set substitute-path /src <the sources' folder>".

Windows: put each .pdb file beside the program of the same name (soundcardlab.pdb beside soundcardlab.exe, the others
in bin), and the crash report itself names the functions and lines; a debugger opens a minidump (SCM_CRASH_DUMP) with
them when their folder is on its symbol path. The PDB files keep the build computer's folders.
