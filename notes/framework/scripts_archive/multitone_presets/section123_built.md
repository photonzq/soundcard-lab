### 123.7 Both dialogs offer the Signal list, and the engine holds the tones' sum at the level limit

The user chose the peak of the sum for the level field, a level for each tone of a custom signal, and CCIF at 13 and
14 kHz with DIN's 70 Hz and 7 kHz besides the signals of REW's panels (Table 309). Both multitone dialogs now have
them: the Generator page's source dialog (`generator.html`, `generator.js`) and the main page's (`index.html`,
`app.js`) each gain a Signal list, Custom followed by the seven two-tone and the three three-tone signals of Table 307,
and a field Tone levels (dB) under Tones (Hz). Their level field reads "Peak level of the sum (dBFS)". The signals and
the arithmetic live in `plot.js`, which both pages load (`MT_SIGNALS`, `mtTones`, `mtPeakDb`, `mtRmsPerPeak`,
`mtSignalOf`).

Picking a signal writes its tones and each tone's level in dB re the strongest, $20 \log_{10}(r_i / r_\mathrm{max})$:
0 and $20 \log_{10}(1/4) = -12.04$ dB for a 4:1 pair, and 0 for equal tones. Typing tones or levels sets the list to
the signal they hold, to 0.01 Hz and 0.01 dB, or to Custom. On sending, the page takes the level field's $L$ as the
combined peak $A = 10^{L/20}$, each typed level $l_i$ as the ratio $r_i = 10^{l_i/20}$, and gives each tone the
amplitude $a_i$ of Eq. 488, so that the amplitudes add up to $A$. A tone without a typed level takes 0 dB, and a
standard signal whose fields still hold it takes its exact ratio rather than the two-decimal levels shown. For SMPTE at
$L = -20$ dBFS, $A = 10^{-20/20} = 0.1$, $a_1 = 0.1 \times 4/5 = 0.08$ and $a_2 = 0.1 \times 1/5 = 0.02$, sent as
$20 \log_{10} 0.08 = -21.94$ dBFS and $20 \log_{10} 0.02 = -33.98$ dBFS. The message carries the signal's key, such
as `smpte`, while the fields still hold the signal, and the gateway keeps it with the source (`signal`, interfaces.md,
Section 8); tones sent without a key make the source a custom one. A preset saves the key with the tones and loads it
back (`preset_file_format.md`, Table 9).

The pages name the signal and give the sum's peak. The Generator page's row reads "Multitone, CCIF", or
"Multitone, 2 tones" for a custom signal, and its level is the sum's peak; in volts it gives the peak $K A$ and the rms
$K A \sqrt{\sum_i r_i^2 / 2} \,/ \sum_i r_i$ of Eq. 488, as it does for the other kinds whose level is a peak. Two
tones of −20 dBFS each on an output of $K = 2$ V per FS give $A = 0.1 + 0.1 = 0.2$, that is
$20 \log_{10} 0.2 = -13.98$ dBFS and $-13.98 + 20 \log_{10}(2/\sqrt{2}) = -10.97$ dBV, a peak of
$2 \times 0.2 = 0.4$ V and an rms of $0.4 \times \sqrt{(0.5^2 + 0.5^2)/2} = 0.2$ V. The main page's sources line
reads "Source 3: multitone, CCIF, -20.0 dBFS peak of the sum", followed by the crest factor the engine reports. A
source set before this change, whose level was each tone's, shows the peak of its tones' sum.

The engine held each tone at the level limit, so a sum could pass the limit. With the limit at −6.02 dBFS (0.5 FS)
and a 1:1 pair whose sum peaks at −3 dBFS, each tone of $10^{-3/20}/2 = 0.708/2 = 0.354$ FS lay under 0.5 FS and was
not held, and the output's samples clipped at the limit instead. The engine now holds the sum of the amplitudes, every
tone scaled alike (`gen_hold_multitone`, `engine/src/gen_commands.cpp`): the same pair plays at
$0.354 \times 0.5/0.708 = 0.25$ FS each, and the reply says "held at the level limit". The reply's amplitude is the
sum as played, which the gateway reports as the source's applied level. An excess of under $10^{-3}$ of the limit
(0.009 dB) is held without a word, since rounding each amplitude to four significant digits adds up to
$5 \times 10^{-4}$. With the limit at its default of 0 dBFS and the level field at most 0 dBFS, no page asks for more.

The engine's command carries the tones as text, "frequency amplitude" pairs in 63 characters (`CommandRecord`,
`engine/src/command_ring.h`), and the gateway cut longer text at that length without a word. Four tones of uneven
levels can need more: 12 345.6, 13 456.7, 14 567.8 and 15 678.9 Hz at −21.3, −23.7, −25.1 and −27.9 dBFS take 71
characters with six significant digits in each amplitude, and the cut left the last amplitude as "0", a silent fourth
tone. The gateway now gives the amplitudes five and then four digits until the text fits, 66 and then 62 characters,
each amplitude then within $5 \times 10^{-4}$ of its value, $20 \log_{10}(1 + 5 \times 10^{-4}) = 0.0043$ dB. Two and
three tones keep six digits, and the frequencies keep their six significant digits as before.

The checks ran on the Linux computer with the files as committed. The engine's `command_checks` (373 checks, 14 of
them the sum's hold), the gateway's `gen_check` (1829, 11 of them the text's room) and `preset_check` (135, 6 of them
the signal's key) pass, with every other engine diagnostic and gateway check; the build gave no warnings. The 30 Node
page checks pass: `page_logic_check` (845) holds 12 new checks of the main page's list, fields, message and sources
line, and `generator_page_check` the row's new summary. `rec_trigger_check` failed once in the second run of every
check, for want of the engine's directory, and passed when run again alone, as it did in the first run.
`usability_interactions_check.py`, which drives the Generator page in a browser against a running program, was not
run; its expected label of the multitone's level is changed to "Peak level of the sum (dBFS)".
