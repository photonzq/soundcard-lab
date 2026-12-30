Examples for soundcardlab
=========================

Python programs that use what the program gives other programs: its REST routes, and the scripts that its FRA page
saves for MATLAB and Python.

rest_example.py
    Controls the program from another program over its REST routes: plays a tone, waits for a fresh spectrum, reads
    the scope trace and the spectrum, and plots them. The program must be running.

rest_fra_example.py
    Measures a frequency response over the REST routes: starts a stepped-sine FRA run with one request that waits
    until the run has ended, prints the points and plots the gain and the phase; with --save STEM it also writes
    STEM.csv, every row of the result as a column, named as the FRA page's Export CSV names them. Ctrl-C cancels the
    run. Each run first plays a short pilot to find its delay, which a path through the air may be too weak for; a
    cable from an output to an input is not. The excitation plays on the outputs ticked on the FRA page, or on
    --outputs, and the run is measured against the lowest of them, which the program names when it starts; with none
    ticked and no --outputs it refuses to start, since the run would then play nothing (the FRA's external mode). The
    program must be running.

rest_fra_progress_example.py
    The same measurement, showing the run's progress while it measures: the run's phase and its count of points, and
    each point's frequency, gain and phase as soon as the gateway sends it. It starts the run without waiting and
    then asks the gateway for each newer status and partial result. It uses rest_fra_example.py, so keep the two
    files together; it takes the same arguments.

rest_persist_example.py
    Takes the scope's persistence picture over the REST routes: plays a tone, switches the persistence on at a size
    of its own, lets the engine count traces for a few seconds, decodes the picture and plots it with axes of time
    and level. The scope's span and trigger stay as they are set. With --read-only it reads the persistence that
    the main page has set, with the level ranges the program reports, and changes nothing. The program must be
    running.

The REST examples ask the gateway for no views when they end, also after an error: the views of a program's page
last after the program has ended, and with them the work the gateway does for them, the meters above all. The
persistence example also switches the persistence off; a main page that is open shows its persistence again once it
sends its own settings (a change of its plot's size or range, or Clear persistence).

fra_script_bode.py
    Plots the measurement and the curve fit's model from scripts that the FRA page saved (Save .py, in the list of
    measurements or in the curve-fit dialog), several at once: gain and phase, data as points, the model as a line,
    and the model's deviation from the data in the band it was fitted over.

fra_script_lti.py
    Uses the model of such a script as a linear system: its poles and zeros with their natural frequencies and Q, a
    check that the file's variables agree, and its step response with the delay applied exactly and as a Pade
    approximant; python-control too where it is installed.

fra_loopback_e2x2.py
    A script that the FRA page saved: the analog loop of an E2x2 audio interface, its line output 1 cabled to its line
    input 1 at 192 kHz, measured by stepped sine from 1 Hz to 95 kHz and fitted with poles and zeros by the program.
    The two fra_script examples take it when no file is given:

        python fra_script_bode.py
        python fra_script_lti.py

Each runs with Python 3.9 or later and NumPy, SciPy and Matplotlib:

    python -m pip install numpy scipy matplotlib

python-control is optional (python -m pip install control). Run an example with --help for its options. A script
that the FRA page saved is Python code, which the examples run to read its variables: run only files you saved
yourself.
