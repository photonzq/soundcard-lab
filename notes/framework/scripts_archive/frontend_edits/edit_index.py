import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


# ---- scope: the engine's trigger types ------------------------------------------------------------------------------
rep('''                <label for="tmode">Trigger</label>
                <select id="tmode">
                    <option value="auto" selected>Auto</option>
                    <option value="normal">Normal</option>
                    <option value="free">Free running</option>
                </select>
                <label for="tslope">Slope</label>
                <select id="tslope">
                    <option value="rising" selected>Rising</option>
                    <option value="falling">Falling</option>
                </select>
                <label for="tlevel">Trigger level (FS)</label>
                <input id="tlevel" type="number" min="-1" max="1" step="0.01" value="0">
                <label for="tchan">Trigger channel</label>
                <select id="tchan"></select>''', '''                <label for="tmode">Trigger mode</label>
                <select id="tmode">
                    <option value="auto" selected>Auto</option>
                    <option value="normal">Normal</option>
                    <option value="free">Free running</option>
                </select>
                <label for="ttype">Trigger type</label>
                <select id="ttype">
                    <option value="edge" selected>Edge</option>
                    <option value="window">Window</option>
                    <option value="pulse">Pulse width</option>
                    <option value="generator">Generator tone</option>
                </select>
                <label for="tchan" data-trig="edge window pulse">Trigger channel</label>
                <select id="tchan" data-trig="edge window pulse"></select>
                <label for="tslope" data-trig="edge">Slope</label>
                <select id="tslope" data-trig="edge">
                    <option value="rising" selected>Rising</option>
                    <option value="falling">Falling</option>
                    <option value="either">Either</option>
                </select>
                <label for="tlevel" data-trig="edge pulse">Trigger level (FS)</label>
                <input id="tlevel" data-trig="edge pulse" type="number" min="-1" max="1" step="0.01" value="0">
                <label for="thyst" data-trig="edge window pulse">Hysteresis (FS)</label>
                <input id="thyst" data-trig="edge window pulse" type="number" min="0" max="1" step="0.001" value="0">
                <label for="twlow" data-trig="window">Window low (FS)</label>
                <input id="twlow" data-trig="window" type="number" min="-1" max="1" step="0.01" value="-0.5">
                <label for="twhigh" data-trig="window">Window high (FS)</label>
                <input id="twhigh" data-trig="window" type="number" min="-1" max="1" step="0.01" value="0.5">
                <label for="twwhen" data-trig="window">Fires when the signal</label>
                <select id="twwhen" data-trig="window">
                    <option value="exit" selected>leaves the window</option>
                    <option value="enter">enters the window</option>
                </select>
                <label for="tpneg" data-trig="pulse">Pulse polarity</label>
                <select id="tpneg" data-trig="pulse">
                    <option value="0" selected>Above the level</option>
                    <option value="1">Below the level</option>
                </select>
                <label for="tpcond" data-trig="pulse">Pulse width is</label>
                <select id="tpcond" data-trig="pulse">
                    <option value="shorter" selected>shorter than the minimum</option>
                    <option value="longer">longer than the maximum</option>
                    <option value="inside">between the two</option>
                    <option value="outside">outside the two</option>
                </select>
                <label for="tpmin" data-trig="pulse">Minimum width (ms)</label>
                <input id="tpmin" data-trig="pulse" type="number" min="0" step="any" value="1">
                <label for="tpmax" data-trig="pulse">Maximum width (ms)</label>
                <input id="tpmax" data-trig="pulse" type="number" min="0" step="any" value="2">
                <label for="tgtone" data-trig="generator">Tone</label>
                <select id="tgtone" data-trig="generator">
                    <option value="0" selected>Tone generator (tone 0)</option>
                </select>
                <label for="tgphase" data-trig="generator">Trigger phase (degrees)</label>
                <input id="tgphase" data-trig="generator" type="number" min="0" max="360" step="any" value="0">
                <label for="tdelta" data-trig="generator">Output-to-input offset (frames)</label>
                <input id="tdelta" data-trig="generator" type="number" step="any" value="0">''')

# ---- spectrum: the 7-term window and the overlap ----------------------------------------------------------------------
rep('''                <select id="window">
                    <option value="flattop" selected>Flat top</option>
                    <option value="blackmanharris">Blackman-Harris</option>
                    <option value="hann">Hann</option>
                    <option value="rect">Rectangular</option>
                </select>''', '''                <select id="window">
                    <option value="flattop" selected>Flat top</option>
                    <option value="blackmanharris7">Blackman-Harris (7 terms)</option>
                    <option value="blackmanharris">Blackman-Harris (4 terms)</option>
                    <option value="hann">Hann</option>
                    <option value="rect">Rectangular</option>
                </select>
                <label for="overlap">Overlap</label>
                <select id="overlap">
                    <option value="0">None</option>
                    <option value="0.5" selected>50 %</option>
                    <option value="0.75">75 %</option>
                    <option value="0.875">87.5 %</option>
                </select>''')

# ---- measurements and signal sources ------------------------------------------------------------------------------
rep('''        <div class="panel">
            <h2>Tone generator</h2>''', '''        <div class="panel">
            <h2>Measurements</h2>
            <div class="form">
                <label for="m-flo">Band from (Hz)</label>
                <input id="m-flo" type="number" min="0" step="any" value="20">
                <label for="m-fhi">Band to (Hz)</label>
                <input id="m-fhi" type="number" min="1" step="any" value="20000">
                <label for="m-harm">Harmonics</label>
                <input id="m-harm" type="number" min="1" max="50" step="1" value="9">
            </div>
            <p class="small" id="m-source"></p>
            <table class="counters" id="m-wave"></table>
            <p></p>
            <table class="counters" id="m-spec"></table>
        </div>
        <div class="panel">
            <h2>Tone generator</h2>''')
rep('''            <div class="buttons"><button id="tone-on">Start</button><button id="tone-off">Stop</button></div>
            <p id="tone-state" class="small"></p>
        </div>''', '''            <div class="buttons"><button id="tone-on">Start</button><button id="tone-off">Stop</button></div>
            <p id="tone-state" class="small"></p>
        </div>
        <div class="panel">
            <h2>Signal sources</h2>
            <div class="form">
                <label for="src-slot">Source</label>
                <select id="src-slot">
                    <option value="0" selected>1</option>
                    <option value="1">2</option>
                    <option value="2">3</option>
                    <option value="3">4</option>
                    <option value="4">5</option>
                    <option value="5">6</option>
                    <option value="6">7</option>
                    <option value="7">8</option>
                </select>
                <label for="src-kind">Kind</label>
                <select id="src-kind">
                    <option value="wave" selected>Square, triangle or sawtooth</option>
                    <option value="white">White noise</option>
                    <option value="pink">Pink noise</option>
                    <option value="sweep">Sine sweep</option>
                    <option value="periodic">Periodic noise</option>
                    <option value="multitone">Multitone</option>
                    <option value="mls">Maximum-length sequence</option>
                    <option value="dc">DC</option>
                </select>
                <label for="src-shape" data-kind="wave">Shape</label>
                <select id="src-shape" data-kind="wave">
                    <option value="0" selected>Square or pulse</option>
                    <option value="1">Triangle</option>
                    <option value="2">Sawtooth</option>
                </select>
                <label for="src-sweep" data-kind="sweep">Sweep</label>
                <select id="src-sweep" data-kind="sweep">
                    <option value="0" selected>Exponential</option>
                    <option value="1">Exponential, synchronized</option>
                    <option value="2">Linear</option>
                </select>
                <label for="src-dist" data-kind="white">Distribution</label>
                <select id="src-dist" data-kind="white">
                    <option value="1" selected>Gaussian</option>
                    <option value="0">Uniform</option>
                </select>
                <label for="src-colour" data-kind="periodic">Spectrum</label>
                <select id="src-colour" data-kind="periodic">
                    <option value="0" selected>White</option>
                    <option value="1">Pink</option>
                </select>
                <label for="src-phases" data-kind="multitone">Phases</label>
                <select id="src-phases" data-kind="multitone">
                    <option value="0" selected>Schroeder</option>
                    <option value="1">Random</option>
                    <option value="2">Zero</option>
                </select>
                <label for="src-freq" data-kind="wave sweep periodic">Frequency (Hz)</label>
                <input id="src-freq" data-kind="wave sweep periodic" type="number" min="0" step="any" value="1000">
                <label for="src-freq2" data-kind="sweep periodic">To frequency (Hz)</label>
                <input id="src-freq2" data-kind="sweep periodic" type="number" min="0" step="any" value="10000">
                <label for="src-tones" data-kind="multitone">Tones (Hz)</label>
                <input id="src-tones" data-kind="multitone" type="text" value="1000 3000">
                <label for="src-level" data-kind="wave white pink sweep periodic multitone mls">Level (dBFS)</label>
                <input id="src-level" data-kind="wave white pink sweep periodic multitone mls" type="number" max="0"
                       step="0.5" value="-20">
                <label for="src-value" data-kind="dc">Value (FS)</label>
                <input id="src-value" data-kind="dc" type="number" min="-1" max="1" step="0.01" value="0">
                <label for="src-duty" data-kind="wave">Duty or symmetry (%)</label>
                <input id="src-duty" data-kind="wave" type="number" min="1" max="99" step="any" value="50">
                <label for="src-phase" data-kind="wave">Starting phase (degrees)</label>
                <input id="src-phase" data-kind="wave" type="number" min="0" max="360" step="any" value="0">
                <label for="src-length" data-kind="sweep">Length (s)</label>
                <input id="src-length" data-kind="sweep" type="number" min="0.01" step="any" value="1">
                <label for="src-fade" data-kind="sweep">Fade (ms)</label>
                <input id="src-fade" data-kind="sweep" type="number" min="0" step="any" value="10">
                <label for="src-repeat" data-kind="sweep">Repeat every (s, 0: once)</label>
                <input id="src-repeat" data-kind="sweep" type="number" min="0" step="any" value="0">
                <label for="src-period" data-kind="periodic multitone">Period (frames)</label>
                <select id="src-period" data-kind="periodic multitone">
                    <option value="4096">4096</option>
                    <option value="8192">8192</option>
                    <option value="16384">16384</option>
                    <option value="32768">32768</option>
                    <option value="65536" selected>65536</option>
                    <option value="131072">131072</option>
                    <option value="262144">262144</option>
                </select>
                <label for="src-order" data-kind="mls">Order</label>
                <input id="src-order" data-kind="mls" type="number" min="2" max="20" step="1" value="16">
                <label for="src-seed" data-kind="white pink periodic">Seed</label>
                <input id="src-seed" data-kind="white pink periodic" type="number" min="1" step="1" value="1">
                <label for="src-ramp" data-kind="wave white pink periodic multitone mls dc">Ramp (ms)</label>
                <input id="src-ramp" data-kind="wave white pink periodic multitone mls dc" type="number" min="0"
                       step="any" value="10">
                <span>Outputs</span>
                <span id="src-outs" class="small">no output stream</span>
                <label for="src-bperiod">Burst period (s)</label>
                <input id="src-bperiod" type="number" min="0" step="any" value="0">
                <label for="src-bon">Burst on time (s)</label>
                <input id="src-bon" type="number" min="0" step="any" value="0">
            </div>
            <div class="buttons">
                <button id="src-start">Start</button><button id="src-stop">Stop</button><button id="src-burst">Set burst</button>
            </div>
            <p id="src-state" class="small"></p>
        </div>''')
p.write_text(s, encoding="utf-8")
print("index.html extended")
