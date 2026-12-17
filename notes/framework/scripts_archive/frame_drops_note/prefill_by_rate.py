"""The playback FIFO's prefill of XMOS's reference firmware at each sampling rate the E2x2 offers, for Table 23 of the
frame-drops note (e2x2_frame_drops.md, Section 10.1). lib_xua v3.5.1 (decouple.xc, lines 28, 39 and 57) sizes the
prefill at compile time from the highest rate, MAX_FREQ, not from the rate in use:

    OUT_BUFFER_PREFILL = (MAX_FREQ / 8000 + 1) * 4 * NUM_USB_CHAN_OUT + 4   bytes   (integer division)

and stores each packet with a 4-byte length word, frames * channels * 4 + 4 bytes. Playback starts, and resumes after
an underflow, once the stored packets reach the prefill. With one packet per microframe (125 us), the number of
packets n that must arrive sets both the silence an underflow inserts (n packets) and, once playback runs, the time a
packet may come late before the FIFO runs dry ((n - 1) packets), as the note's Section 6.5 derives for 192 kHz.

Inputs: MAX_FREQ = 192000 and NUM_USB_CHAN_OUT = 6 (the E2x2's playback, framework_plan.md Section 65.1; 4 bytes per
sample there). At rates that are not a multiple of 8 kHz the packets alternate between floor and ceil of f_s / 8000
frames; the worst case (smaller packets first) is used, and the best case is printed beside it.

    python prefill_by_rate.py"""
import math

MAX_FREQ = 192_000        # Hz, the highest rate the E2x2 offers (framework_plan.md, Section 65.1)
N_CH = 6                  # playback channels of the E2x2's USB interface (framework_plan.md, Section 65.1)
SLOT = 4                  # bytes per sample as lib_xua stores it (decouple.xc v3.5.1, line 28, "* 4")
LEN_WORD = 4              # bytes of the length word stored with each packet (decouple.xc v3.5.1, lines 31 and 39)
MICROFRAME_US = 125.0     # high-speed USB microframe, one packet each way per microframe (the note's Section 8.1)
RATES = [44_100, 48_000, 88_200, 96_000, 176_400, 192_000]


def prefill_bytes():
    return (MAX_FREQ // 8000 + 1) * SLOT * N_CH + LEN_WORD


def packets_to_prefill(fs, small_first=True):
    """Packets that must arrive before the stored bytes reach the prefill; packet sizes floor/ceil of fs/8000."""
    per = fs / 8000
    lo, hi = math.floor(per), math.ceil(per)
    target, stored, n, acc = prefill_bytes(), 0, 0, 0.0
    while stored < target:
        # a fractional accumulator gives the sequence of packet sizes; small_first starts it at the small size
        acc += per
        frames = math.floor(acc) if small_first else math.ceil(acc)
        acc -= frames
        if lo == hi:
            frames = lo
        stored += frames * N_CH * SLOT + LEN_WORD
        n += 1
    return n


def main():
    p = prefill_bytes()
    print(f"prefill = ({MAX_FREQ} // 8000 + 1) * {SLOT} * {N_CH} + {LEN_WORD} = {p} bytes")
    print(f"{'f_s (Hz)':>9} {'frames/packet':>14} {'bytes/packet':>13} {'n worst':>8} {'n best':>7} "
          f"{'silence (us)':>13} {'silence (frames)':>17} {'late margin (us)':>17}")
    for fs in RATES:
        per = fs / 8000
        b_lo = math.floor(per) * N_CH * SLOT + LEN_WORD
        b_hi = math.ceil(per) * N_CH * SLOT + LEN_WORD
        n_w, n_b = packets_to_prefill(fs, True), packets_to_prefill(fs, False)
        sil_us = n_w * MICROFRAME_US
        print(f"{fs:>9} {per:>14.4f} {b_lo:>6}-{b_hi:<6} {n_w:>8} {n_b:>7} {sil_us:>13.0f} "
              f"{sil_us * 1e-6 * fs:>17.1f} {(n_w - 1) * MICROFRAME_US:>17.0f}")


if __name__ == "__main__":
    main()
