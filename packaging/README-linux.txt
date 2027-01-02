soundcardlab: a sound-card measurement program for Linux

A spectrum analyser, oscilloscope, signal generator, lock-in amplifier, frequency-response analyser and meters that use
a PC audio interface as the digitiser. The program runs as two processes, the engine (the sound card's streams and the
signal processing) and the gateway (the pages), and shows its pages in a web browser.

Requirements
  A 64-bit Linux with ALSA's library libasound.so.2 (package libasound2 on Debian and Ubuntu, alsa-lib elsewhere; every
  desktop distribution has it) and a glibc at least as new as the one the package was built with (2.38 for a build on
  Ubuntu 24.04). The engine also runs PipeWire's tools, which are not part of the package, for the input's controls and
  for naming the source that PipeWire records in shared mode:
    pw-dump and pw-cli   package pipewire-bin on Ubuntu and Debian, pipewire-utils on Fedora, pipewire on Arch,
                         pipewire-tools on openSUSE
    wpctl                package wireplumber
  Without them the program still measures; the engine names the missing tool, its package and what is lost.
  Suggested: a math font for the formulas in the pages' explanations (fonts-lmodern on Ubuntu and Debian, stix-fonts
  on Fedora, otf-latinmodern-math on Arch). Without one the browser draws them with the system's fonts, and their
  brackets do not stretch. The font is needed on the computer whose browser shows the pages: opened from another
  computer, the pages take that computer's fonts (Cambria Math on Windows).

If it does not start: "version `GLIBC_2.38' not found"
  A Linux program runs only where the system's glibc (the C library every program uses) is at least as new as the one
  it was built with; every newer glibc runs it. On an older system the programs do not start at all, and the system's
  loader says why, one line for each version it lacks, for example:
    ./soundcardlab: /lib/x86_64-linux-gnu/libc.so.6: version `GLIBC_2.38' not found (required by ./soundcardlab)
  The highest number named is the oldest glibc the package runs on. This computer's glibc is at the end of the first
  line of
    ldd --version
  (2.35 on Ubuntu 22.04, for example). On an older one, either use the package on a newer distribution (Ubuntu 24.04,
  Debian 13, Fedora 39, RHEL 10 or later, or a rolling one such as Arch), or build the program from its source on this
  computer, which links it against this computer's glibc: BUILDING.md in the source, "A fresh Linux machine, step by
  step". When ALSA's library is missing instead, the message names it ("error while loading shared libraries:
  libasound.so.2: cannot open shared object file"): install libasound2 (Debian, Ubuntu) or alsa-lib (elsewhere).

The group audio (once per computer)
  The engine's audio threads ask for real-time priority, which Linux gives only to users allowed it; without it the
  program works, but the sound may drop out under load. The same group also gives access to the sound card itself
  where no desktop session grants it (for example over SSH), which the default exclusive mode needs. To join the group
  and let it use real-time priority:
    sudo usermod -aG audio "$USER"
    printf '@audio - rtprio 95\n@audio - memlock unlimited\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
  then log out and in again (a new SSH session counts). The engine prints at start whether its threads got real-time
  priority.

A headset's microphone that is not recorded
  On some machines the BIOS declares a headset jack's output but not its microphone, so Linux keeps recording the
  built-in microphones with a headset plugged in. This is a fault of the machine, fixed once per machine with a
  setting of the sound driver; the source's engine/README.md (Linux set-up, step 4) shows how to check for it and the
  setting.

Starting
  Run ./soundcardlab in a terminal. It starts the engine and the gateway, whose messages show in the terminal, and opens
  the page (http://127.0.0.1:8765/) in the default browser through xdg-open when it runs in a desktop session
  (DISPLAY or WAYLAND_DISPLAY set). Started over SSH, by cron or as a service, it opens no browser and prints the
  page's address instead. Other computers and phones on the network can open it too (see below).
  The first start on a computer takes about a minute longer: before the engine starts, the launcher measures the
  fastest way to compute each FFT length the pages offer and keeps it in a file (fftw-wisdom.txt in
  ~/.cache/soundcard-engine), which the engine and the gateway read; its lines in the terminal say what it does, and
  Ctrl+C meanwhile stops it at once, keeping what it measured. Later starts find every length there and go on at
  once. ./soundcardlab --measure-fft measures alone and starts nothing.

  ./soundcardlab --shared               the input and the output through PipeWire's or PulseAudio's shared device, so
                                        that other programs keep using the sound card (by default the engine opens the
                                        card itself, exclusively)
  ./soundcardlab --port 8766            another first port for the page; a port another program holds is passed
                                        over for the next free one, and the launcher names the page's port
  ./soundcardlab --port-tries 4         how many ports are tried from it (16 by default), and so how many copies of
                                        the program may run at once: one for each sound card, or several on one card
                                        with --shared; each copy has an engine of its own, while an engine started
                                        by hand (bin/engine) is used and left running
  ./soundcardlab --local-only           the page on this computer only (see below)
  ./soundcardlab --ipv6                 IPv6 as well as IPv4 (see below)
  ./soundcardlab --no-browser           does not open the page
  ./soundcardlab --no-mdns              does not announce the program on the network (see below)
  ./soundcardlab --mdns-name "Bench 3"  announces it under another name (see below)
  ./soundcardlab --engine-arg --help    passes an option to the engine (bin/engine --help lists them)
  ./soundcardlab --help                 all options

The application menu (once per folder)
  ./install-desktop-entry.sh adds soundcardlab to the desktop's application menu for this user, with its icon.
  The entry starts ./soundcardlab of this folder in a terminal, where its messages show and Ctrl+C stops it. The
  script writes only into the home folder (~/.local/share/applications and ~/.local/share/icons) and needs no
  administrator. The entry names this folder: run the script again after moving the folder.
  ./install-desktop-entry.sh --remove takes the entry and the icon out again.

Opening the page from another device
  Other computers and phones on the network open the page at http://<this computer's address>:8765/; the gateway
  prints these addresses when it starts (a firewall such as ufw may need port 8765 opened). The gateway asks for no
  password, so everyone on that network can control the instrument and what it plays. On a network you do not trust,
  start with --local-only, which keeps the page to this computer, and reach it through an SSH tunnel: on the other
  computer run
    ssh -L 8765:127.0.0.1:8765 <user>@<this computer>
  and open http://127.0.0.1:8765/ there.

  By name: the gateway announces itself on the network by mDNS as "soundcardlab on <this computer's name>" and
  prints that name, so that http://<this computer's name>.local:8765/ opens the page on computers and phones that
  resolve names ending in .local, and service browsers list it. --mdns-name gives another name (at most 63 bytes,
  no dot or backslash); --no-mdns switches the announcement off, and --local-only leaves it out.
  The announcement goes through Avahi (avahi-daemon), which an Ubuntu desktop runs; without it the page opens by
  its address alone, and the gateway prints why.

  The gateway listens on IPv4 alone unless asked. With --ipv6 it listens on IPv6 as well and prints this computer's
  IPv6 addresses beside the IPv4 ones (open one as http://[address]:8765/); --local-only --ipv6 adds
  http://[::1]:8765/. --host also takes an IPv6 address: --host :: is every interface on both, and any other IPv6
  address is listened on alone.

  Over Wi-Fi, a wireless card that saves power sleeps between packets, so a page waits up to a few hundred
  milliseconds whenever little is being sent (measured idle: 69 ms on average and 303 ms at worst with power saving
  on, 7 ms and 71 ms with it off, 2 ms over a cable). The live traces keep the card awake, but a click on a quiet page
  waits for it. On a computer on mains power, switch it off for every Wi-Fi connection (NetworkManager, as on Ubuntu,
  Debian, Fedora and most desktops):
    printf '[connection]\nwifi.powersave = 2\n' | sudo tee /etc/NetworkManager/conf.d/wifi-powersave-off.conf
    sudo systemctl restart NetworkManager
  or for one connection only (nmcli connection show lists the names; 2 means off, 3 on):
    sudo nmcli connection modify "<connection name>" 802-11-wireless.powersave 2
    sudo nmcli connection up "<connection name>"
  The device that opens the page may save power too: on a laptop on mains power, set its wireless adapter to maximum
  performance.

Stopping
  Press Ctrl+C in the terminal, or click Shut down in Settings (the gear at the top right of every page), which asks
  first. The engine ramps its output down and the gateway closes its pages. If either program stops by itself, the other is stopped too.
  Closing the terminal does not stop them: they keep running, as they do when an SSH session ends.

Running over SSH
  Start the launcher with its output in a file, so that the programs' messages are kept after you log out:

    cd soundcardlab-<version>-linux-x86_64
    ./soundcardlab --no-browser > ~/soundcardlab.log 2>&1 &

  Then end the SSH session: the instrument keeps running. Open the page from another computer at
  http://<this computer's address>:8765/ (the gateway prints the addresses at start, in the log), and stop it with
  Shut down in a page's Settings, or with `pkill -INT -x soundcardlab` on this computer.

What the program keeps on this computer
  The program runs from this folder and installs nothing, apart from the menu entry that ./install-desktop-entry.sh
  adds when you run it. Outside this folder it keeps:
  - ~/soundcard-recordings, the data folder. It holds your recordings, and in its subfolders the presets (presets),
    the calibrations (calibration, where current.txt names the one in force), the snapshots, the impedance sets, the
    lock-in history and the Meters log. Its subfolder settings holds what the next start restores: the interface you
    last picked in Settings (last_interface.json), reopened at start when it is plugged in, and the active channels
    of each device (active_channels.json).
  - ~/.cache/soundcard-engine/fftw-wisdom.txt (under $XDG_CACHE_HOME when that is set): the FFT plans the launcher
    measures, measured again when the file is missing.
  - The recorder's status files, while it records, in $XDG_RUNTIME_DIR/soundcard-recorder (without that variable,
    in ~/.local/state/soundcard-recorder).
  - While the programs run, their shared memory in /dev/shm, which they remove when they stop. Each engine's empty
    lock file there (scm-<your user id>-engine-lock) stays until the computer restarts.
  - In each browser that opened the pages: their own settings, in the browser's storage for the page's address.
  When it opens an input, the engine also sets the card's digital capture controls to 0 dB, and a gain you set in
  the pages stays set in the card's mixer, or in PipeWire's for the shared input. Stopping or removing the program
  does not change these back.

Uninstalling or reinstalling
  Stop the program first with Shut down in Settings.
  - To update or reinstall: unpack the new package and start it from its own folder. The files above are kept and
    used again. The menu entry names the folder, so run ./install-desktop-entry.sh again from the new one. To start
    from the program's defaults instead, first delete ~/soundcard-recordings/settings; your recordings, presets and
    calibrations stay.
  - To uninstall: run ./install-desktop-entry.sh --remove if you added the menu entry, then delete this folder. To
    remove what the program kept as well:
      rm -rf ~/.cache/soundcard-engine ~/.local/state/soundcard-recorder
      rm -rf ~/soundcard-recordings/settings
    Delete ~/soundcard-recordings only if you no longer need the recordings, presets and calibrations in it; close
    port 8765 again if you opened it in a firewall such as ufw; and clear the stored data of the page's address in
    each browser.

MATLAB and Python
  The FRA page saves a measurement, with its curve fit of poles and zeros, as a script for MATLAB or for Python (Save .m
  and Save .py, in the list of measurements and in the curve-fit dialog). The folder examples holds Python programs
  that use such scripts, and one saved from a measured analog loop to try them on; examples/README.txt says how.

Folders
  soundcardlab   the launcher
  bin/           engine, gateway, recorder (each can also be started by hand; --help lists its options), and
                 libscmfft.so, the FFT library that the engine and the gateway load and the launcher measures with
  web/           the pages
  examples/      Python programs that use the program: its REST routes, and the scripts the FRA page saves
  licenses/      the program's licence and those of the components it contains
