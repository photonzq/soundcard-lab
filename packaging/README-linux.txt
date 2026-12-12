Sound-card measurement program for Linux

A spectrum analyser, oscilloscope, signal generator, lock-in amplifier, frequency-response analyser and meters that use
a PC audio interface as the digitiser. The program runs as two processes, the engine (the sound card's streams and the
signal processing) and the gateway (the pages), and shows its pages in a web browser.

Requirements
  A 64-bit Linux with ALSA (every desktop distribution) and a glibc at least as new as the one the package was built
  with. Optional, for the input's controls and for naming the devices that PipeWire uses:
    pw-dump (package pipewire-bin on Debian and Ubuntu, pipewire elsewhere), wpctl (wireplumber), amixer (alsa-utils).
  The engine says plainly which of these is missing and what is lost without it.

Real-time priority (once per computer)
  The engine's audio threads ask for real-time priority, which Linux gives only to users allowed it. Without it the
  program works, but the sound may drop out under load. To allow it for the members of the group audio:
    printf '@audio - rtprio 95\n@audio - memlock unlimited\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
    sudo usermod -aG audio "$USER"
  then log out and in again. The engine prints at start whether its threads got real-time priority.

Starting
  Run ./soundcard in a terminal. It starts the engine and the gateway, whose messages show in the terminal, and opens
  the page (http://127.0.0.1:8765/) in the default browser through xdg-open.

  ./soundcard --shared               the input and the output through PipeWire's or PulseAudio's shared device, so
                                     that other programs keep using the sound card (by default the engine opens the
                                     card itself, exclusively)
  ./soundcard --port 8766            another port for the page
  ./soundcard --no-browser           does not open the page
  ./soundcard --engine-arg --help    passes an option to the engine (bin/engine --help lists them)
  ./soundcard --help                 all options

Stopping
  Press Ctrl+C in the terminal, or close it. The engine ramps its output down and the gateway closes its pages. If
  either program stops by itself, the other is stopped too.

Your data
  Recordings, snapshots and calibration files are saved in ~/soundcard-recordings. The recorder keeps small status
  files in $XDG_RUNTIME_DIR, and the programs share memory through /dev/shm while they run.

Folders
  soundcard   the launcher
  bin/        engine, gateway, recorder (each can also be started by hand; --help lists its options)
  web/        the pages
  licenses/   the program's licence and those of the components it contains
