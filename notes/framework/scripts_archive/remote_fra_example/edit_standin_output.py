"""Changes remote_fra_example/standin_check.py for the REST FRA examples without --output (edit_drop_output_arg.py):
the complete run checks that the start names the lowest output ticked on the FRA page (output 1, sent as 0) and that
the example says so; the run with --outputs 2 checks the start's `output` 1 too and the words "against output 2"; and a
mask naming an output the stream lacks is refused before any start. Each anchor must be found exactly once; line
endings are kept. Run in notes/framework/scripts_archive/remote_fra_example:

    python edit_standin_output.py"""

P = "standin_check.py"
EDITS = [
    ("""exits 0 and ends with a views message that asks for nothing; and that a run whose status ends failed exits 2 with the
status's message.""",
     """exits 0 and ends with a views message that asks for nothing, the start naming the lowest output ticked on the FRA
page as the one measured against, as the gateway takes it, and the example saying so; and that a run whose status ends
failed exits 2 with the status's message."""),
    ("""since the gateway would run the FRA's external mode (interfaces.md, Section 13.14); with --outputs given they start.""",
     """since the gateway would run the FRA's external mode (interfaces.md, Section 13.14); with --outputs given they start,
measured against the mask's lowest output, and a mask naming an output the stream lacks is refused before any start."""),
    ("""r = run_example("rest_fra_example.py", "--points", "15", "--low", "100", "--high", "10000", "--output", "2",
                "--response", "1", "--save", str(stem), "--no-show")""",
     """r = run_example("rest_fra_example.py", "--points", "15", "--low", "100", "--high", "10000", "--response", "1",
                "--save", str(stem), "--no-show")"""),
    ("""check("the start: method stepped, 15 points, output 2 sent as 1, response 1 as 0, the generator as -1",
      (start.get("method"), start.get("points"), start.get("output"), start.get("response"), start.get("reference"))
      == ("stepped", 15, 1, 0, -1), start)""",
     """check("the start: method stepped, 15 points, output 1 (the lowest ticked) sent as 0, response 1 as 0, the "
      "generator as -1", (start.get("method"), start.get("points"), start.get("output"), start.get("response"),
                          start.get("reference")) == ("stepped", 15, 0, 0, -1), start)
check("it names the output measured against", "against output 1" in r.stdout, r.stdout.splitlines()[:1])"""),
    ("""check("with --outputs 2 the run starts with that mask and completes", r.returncode == 0 and starts and
      starts[-1].get("outputs") == 2, (r.returncode, starts[-1:] if starts else None))""",
     """check("with --outputs 2 the run starts with that mask, against output 2 (sent as 1), and completes",
      r.returncode == 0 and starts and starts[-1].get("outputs") == 2 and starts[-1].get("output") == 1 and
      "against output 2" in r.stdout, (r.returncode, starts[-1:] if starts else None))
StandIn.posts.clear()
r = run_example("rest_fra_example.py", "--outputs", "4", "--no-show")
starts = [m for m in StandIn.posts if m.get("type") == "fra" and m.get("action") == "start"]
check("--outputs 4 (output 3, which the stand-in's two outputs lack) refused, exit code 1, no start sent",
      r.returncode == 1 and not starts and "the stream has outputs 1 to 2" in r.stderr, r.stderr.strip())"""),
]


def main():
    with open(P, encoding="utf-8", newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    for old, new in EDITS:
        assert text.count(old) == 1, old[:60]
        text = text.replace(old, new)
    with open(P, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", nl))
    print(P, len(EDITS), "edits")


if __name__ == "__main__":
    main()
