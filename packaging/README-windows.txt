soundcardlab: a sound-card measurement program for Windows

A spectrum analyser, oscilloscope, signal generator, lock-in amplifier, frequency-response analyser and meters that use
a PC audio interface as the digitiser. The program runs as two processes, the engine (the sound card's streams and the
signal processing) and the gateway (the pages), and shows its pages in a web browser.

Requirements
  Windows 10 or 11, 64-bit. Nothing else needs to be installed.

Starting
  Double-click soundcardlab.exe, or run it from a console. It starts the engine and the gateway in its own window, where
  both write their messages, and opens the page (http://127.0.0.1:8765/) in the default browser. Other computers and
  phones on the network can open it too (see below).
  The first start on a computer takes about a minute longer: before the engine starts, the launcher measures the
  fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in
  %LOCALAPPDATA%\soundcard-engine), which the engine and the gateway read; its lines in the window say what it does,
  and Ctrl+C meanwhile stops it at once, keeping what it measured. Later starts find every length there and go on at
  once. soundcardlab.exe --measure-fft measures alone and starts nothing.

  soundcardlab.exe --shared               the input and the output in shared mode, so that other programs keep using the
                                          devices (by default the engine opens both exclusively)
  soundcardlab.exe --port 8766            another first port for the page; a port another program holds is passed
                                          over for the next free one, and the launcher names the page's port
  soundcardlab.exe --port-tries 4         how many ports are tried from it (16 by default), and so how many copies of
                                          the program may run at once: one for each sound card, or several on one
                                          card with --shared; each copy has an engine of its own, while an engine
                                          started by hand (bin\engine.exe) is used and left running
  soundcardlab.exe --local-only           the page on this computer only (see below)
  soundcardlab.exe --ipv6                 IPv6 as well as IPv4 (see below)
  soundcardlab.exe --no-browser           does not open the page
  soundcardlab.exe --no-mdns              does not announce the program on the network (see below)
  soundcardlab.exe --mdns-name "Bench 3"  announces it under another name (see below)
  soundcardlab.exe --engine-arg --help    passes an option to the engine (bin\engine.exe --help lists them)
  soundcardlab.exe --help                 all options

ASIO® drivers
  Settings (the gear at the top right of every page) lists the ASIO drivers installed on this computer among the input
  and output devices, as "ASIO: " followed by the driver's name. Choosing one opens that driver for both the input and
  the output, with every channel it has, and offers its buffer sizes in frames; choosing a Windows device again closes
  the driver. ASIO is a registered trademark of Steinberg Media Technologies GmbH.

Opening the page from another device
  Other computers and phones on the network open the page at http://<this computer's address>:8765/; the gateway
  prints these addresses when it starts, and Windows asks once whether to let the gateway through its firewall.
  The gateway asks for no password, so everyone on that network can control the instrument and what it plays. On a
  network you do not trust, start with --local-only, which keeps the page to this computer. Where this computer runs
  an SSH server, a tunnel then reaches it from another computer: on the other computer run
    ssh -L 8765:127.0.0.1:8765 <user>@<this computer>
  and open http://127.0.0.1:8765/ there.

  By name: the gateway announces itself on the network by mDNS as "soundcardlab on <this computer's name>" and
  prints that name, so that http://<this computer's name>.local:8765/ opens the page on computers and phones that
  resolve names ending in .local, and service browsers list it. --mdns-name gives another name (at most 63 bytes,
  no dot or backslash); --no-mdns switches the announcement off, and --local-only leaves it out.
  The announcement goes through Windows's own DNS Client, which needs nothing installed and no firewall change.

  The gateway listens on IPv4 alone unless asked. With --ipv6 it listens on IPv6 as well and prints this computer's
  IPv6 addresses beside the IPv4 ones (open one as http://[address]:8765/); --local-only --ipv6 adds
  http://[::1]:8765/. --host also takes an IPv6 address: --host :: is every interface on both, and any other IPv6
  address is listened on alone.

  Over Wi-Fi, a wireless adapter that saves power sleeps between packets, so a page waits up to a few hundred
  milliseconds whenever little is being sent; the live traces keep it awake, but a click on a quiet page waits for it.
  On a computer on mains power, set the adapter to maximum performance where Windows offers it: Control Panel, Power
  Options, Change plan settings, Change advanced power settings, Wireless Adapter Settings, Power Saving Mode, Maximum
  Performance. Some adapters offer a power-saving setting of their own instead, in Device Manager, the adapter's
  Advanced tab. The device that opens the page may save power too.

Stopping
  Press Ctrl+C in the window, close it, or click Shut down in Settings (the gear at the top right of every page),
  which asks first. The engine ramps its output down and puts back any audio setting it changed, and the gateway closes its pages. If either
  program stops by itself, the other is stopped too.

What the program keeps on this computer
  The program runs from this folder and installs nothing: no service, no start menu entry and no registry key of its
  own. Outside this folder it keeps:
  - %USERPROFILE%\soundcard-recordings, the data folder. It holds your recordings, and in its subfolders the presets
    (presets), the calibrations (calibration, where current.txt names the one in force), the snapshots, the impedance
    sets, the lock-in history and the Meters log. Its subfolder settings holds what the next start restores: the
    interface you last picked in Settings (last_interface.json), reopened at start when it is plugged in, and the
    active channels of each device (active_channels.json).
  - %LOCALAPPDATA%\soundcard-engine: fftw-wisdom.txt, the FFT plans the launcher measures (measured again when the
    file is missing), and sysfx_journal.txt, the engine's note of the Windows audio settings it has changed, so that
    it can put them back after a crash (a second copy started beside the first writes sysfx_journal-2.txt, and so on).
  - %LOCALAPPDATA%\soundcard-recorder: the recorder's status files, while it records.
  - The firewall rule that Windows adds for gateway.exe when you let it through the first time.
  - In each browser that opened the pages: their own settings, in the browser's storage for the page's address.
  - Crash dump files, only in a folder you name with SCM_CRASH_DUMP (see If a program crashes).
  When it opens an input, the engine also sets Windows's own software gain of that input to 0 dB, and a gain you set
  in the pages stays set, as it would in Windows's sound settings. Stopping or removing the program does not change
  these back.

Uninstalling or reinstalling
  Stop the program first with Shut down in Settings, so that the engine puts back any Windows audio setting it has
  changed. If it last stopped by crashing, start it once and shut it down again before deleting its files, or switch
  the input's enhancements back on in Windows's sound settings.
  - To update or reinstall: unpack the new package and start it from its own folder. The files above are kept and
    used again. To start from the program's defaults instead, first delete the folder settings in
    soundcard-recordings; your recordings, presets and calibrations stay.
  - To uninstall: delete this folder. To remove what the program kept as well, delete
    %LOCALAPPDATA%\soundcard-engine and %LOCALAPPDATA%\soundcard-recorder; delete %USERPROFILE%\soundcard-recordings
    only if you no longer need the recordings, presets and calibrations in it; remove the rule for gateway.exe under
    Windows Security, Firewall & network protection, Allow an app through firewall; and clear the stored data of the
    page's address in each browser.
  In PowerShell, for example:
    Remove-Item -Recurse -Force "$env:LOCALAPPDATA\soundcard-engine", "$env:LOCALAPPDATA\soundcard-recorder"
    Remove-Item -Recurse -Force "$HOME\soundcard-recordings\settings"

If a program crashes
  The engine, the gateway and the recorder write a short report on a crash: the error, the registers and each frame
  of the stack as program and offset. The engine's and the gateway's go to the launcher's window (start
  soundcardlab.exe from a console window, or with its output in a file, to keep them); the recorder's go into its log
  in the recording folder. To have a crash also write a dump file for a debugger, set the variable SCM_CRASH_DUMP to a
  folder before starting, for example in PowerShell:  $env:SCM_CRASH_DUMP = "$HOME\crash-dumps"; .\soundcardlab.exe

If Windows warns about the program
  The programs are not signed, so Windows may show "Windows protected your PC" the first time. Choose "More info" and
  "Run anyway" if you trust where the package came from.

MATLAB and Python
  The FRA page saves a measurement, with its curve fit of poles and zeros, as a script for MATLAB or for Python (Save .m
  and Save .py, in the list of measurements and in the curve-fit dialog). The folder examples holds Python programs
  that use such scripts, and one saved from a measured analog loop to try them on; examples\README.txt says how.

Folders
  soundcardlab.exe   the launcher
  bin\               engine.exe, gateway.exe, recorder.exe (each can also be started by hand; --help lists its options),
                     and scmfft.dll, the FFT library that the engine and the gateway load and the launcher measures with
  web\               the pages
  examples\          Python programs that use the program: its REST routes, and the scripts the FRA page saves
  licenses\          the program's licence and those of the components it contains
