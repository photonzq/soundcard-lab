"""Removes --output from the REST FRA examples (frontend/examples/rest_fra_example.py and, through its use of that file,
rest_fra_progress_example.py), as the user asked: the gateway requires a start's `output` but measures against the
lowest output of the mask in force (gateway/src/fra.cpp, the start), so --output chose nothing unless --outputs was
given too. The examples now take the mask in force (--outputs, or else the FRA page's ticks, the state's
fra_out.outputs), check it against the output stream's channels, send its lowest output as `output`, and name that
output when they start. Each anchor must be found exactly once; line endings are kept. Run from the repository's root:

    python edit_drop_output_arg.py"""

EDITS = {
    "frontend/examples/rest_fra_example.py": [
        ("""                               [--output 1] [--response 1] [--reference 0] [--outputs MASK] [--settle-ms 50]
                               [--dwell-ms 100] [--timeout 600] [--save STEM] [--no-show]""",
         """                               [--response 1] [--reference 0] [--outputs MASK] [--settle-ms 50] [--dwell-ms 100]
                               [--timeout 600] [--save STEM] [--no-show]"""),
        ("""1, as on the pages. --output is the output the response is measured against and --response the input that receives
it. --reference 0 measures against the generator, --reference N against input N (H1 = response / reference).""",
         """1, as on the pages. --response is the input that receives the response. --reference 0 measures against the
generator, --reference N against input N (H1 = response / reference)."""),
        ("""--outputs is the mask of the outputs the excitation
plays on (bit 0 = output 1), which the FRA page's output boxes then show; left out, it stays as the gateway holds it,
the FRA page's boxes. With none ticked there the example refuses to start, since the gateway would then run the FRA's
external mode, averaging the inputs with nothing played until stopped (interfaces.md, Section 13.14).""",
         """--outputs is the mask of the outputs the excitation
plays on (bit 0 = output 1), which the FRA page's output boxes then show; left out, it stays as the gateway holds it,
the FRA page's boxes. The run is measured against the lowest output of that mask, which the example names when it
starts (the gateway takes a start's `output` as that output, whatever is sent). With none ticked there the example
refuses to start, since the gateway would then run the FRA's external mode, averaging the inputs with nothing played
until stopped (interfaces.md, Section 13.14)."""),
        ("""    for name, ch, n in (("--output", args.output, out["channels"]), ("--response", args.response, inp["channels"]),
                        ("--reference", args.reference, inp["channels"])):
        if not (name == "--reference" and ch == 0) and not 1 <= ch <= n:
            raise RuntimeError(f"{name} {ch}: the stream has channels 1 to {n}")""",
         """    for name, ch, n in (("--response", args.response, inp["channels"]), ("--reference", args.reference, inp["channels"])):
        if not (name == "--reference" and ch == 0) and not 1 <= ch <= n:
            raise RuntimeError(f"{name} {ch}: the stream has channels 1 to {n}")"""),
        ("""    if not args.outputs and shared == 0:
        raise RuntimeError("no output is ticked on the FRA page, so the run would play nothing and average the inputs "
                           "until stopped (the FRA's external mode): tick an output there, or give --outputs")""",
         """    if not args.outputs and shared == 0:
        raise RuntimeError("no output is ticked on the FRA page, so the run would play nothing and average the inputs "
                           "until stopped (the FRA's external mode): tick an output there, or give --outputs")
    if args.outputs and (args.outputs < 0 or args.outputs >> out["channels"]):
        raise RuntimeError(f"--outputs {args.outputs}: the stream has outputs 1 to {out['channels']} "
                           f"(bits 0 to {out['channels'] - 1})")
    # The run is measured against the lowest output of the mask in force (gateway/src/fra.cpp, the start): the start's
    # `output` names it, and the gateway requires that field but takes the mask's lowest output whatever it says.
    mask = args.outputs or shared or 0
    args.measured_output = (mask & -mask).bit_length() - 1 if mask else None  # from 0; None: the gateway holds it"""),
        ("""                 output=args.output - 1, response=args.response - 1, reference=args.reference - 1)""",
         """                 output=args.measured_output or 0, response=args.response - 1, reference=args.reference - 1)"""),
        ("""def fra_reply(answer):""",
         """def on_output(args):
    \"\"\"The words that name the output the run is measured against.\"\"\"
    if args.measured_output is None:
        return "on the outputs ticked on the FRA page"
    return f"against output {args.measured_output + 1}"


def fra_reply(answer):"""),
        ("""    print(f"measuring {args.points} points from {args.low:g} to {args.high:g} Hz at {args.dbfs:g} dBFS; "
          f"waiting up to {args.timeout:g} s")""",
         """    print(f"measuring {args.points} points from {args.low:g} to {args.high:g} Hz at {args.dbfs:g} dBFS "
          f"{on_output(args)}; waiting up to {args.timeout:g} s")"""),
        ("""    ap.add_argument("--output", type=int, default=1, help="the output measured against, from 1")
""", ""),
    ],
    "frontend/examples/rest_fra_progress_example.py": [
        ("""    print(f"measuring {args.points} points from {args.low:g} to {args.high:g} Hz at {args.dbfs:g} dBFS")""",
         """    print(f"measuring {args.points} points from {args.low:g} to {args.high:g} Hz at {args.dbfs:g} dBFS "
          f"{fra.on_output(args)}")"""),
    ],
}


def main():
    for path, edits in EDITS.items():
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        nl = "\r\n" if "\r\n" in text else "\n"
        text = text.replace("\r\n", "\n")
        for old, new in edits:
            assert text.count(old) == 1, (path, old[:60])
            text = text.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace("\n", nl))
        print(path, len(edits), "edits")


if __name__ == "__main__":
    main()
