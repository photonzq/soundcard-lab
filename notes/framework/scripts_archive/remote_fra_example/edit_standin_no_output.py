"""Adds the no-output and external-mode cases to remote_fra_example/standin_check.py."""
p = "standin_check.py"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
t = t.replace("\r\n", "\n")
subs = [
# the docstring
("""and that a run that never ends is cancelled after --timeout with exit code 1.
""",
"""and that a run that never ends is cancelled after --timeout with exit code 1.

With no output ticked on the FRA page (the state's fra_out.outputs 0), both examples refuse to start, sending no start,
since the gateway would run the FRA's external mode (interfaces.md, Section 13.14); with --outputs given they start.
A run that turns out external (its result carrying the `external` object, or its status the kind "external") ends
the example with exit code 2 and that reason, the progress example cancelling the run, and nothing is plotted.
"""),
# the result's external variant
("""    if partial:
        r["partial"] = True
    return r
""",
"""    if partial:
        r["partial"] = True
    if StandIn.external:  # the FRA's external mode (interfaces.md, Section 13.14)
        r.update(output=-1, level_dbfs=None, reference=1,
                 external={"mode": 1, "segments": 12, "equivalent": 12.0, "rejected": 0, "breaks": 0, "missed": 0,
                           "nfft": 8192, "hop": 4096, "bin_hz": 5.86, "delay_s": 0.0, "tau_w_s": 0.0, "hits": 1,
                           "low_hz": 100.0, "high_hz": 10000.0})
    return r
"""),
("""    plan = "complete"     # the timeline's run: "complete", "failed" or "stuck"
""",
"""    plan = "complete"     # the timeline's run: "complete", "failed", "stuck" or "external"
    shared = 1            # the state's fra_out.outputs, the FRA page's output boxes
    external = False      # the simple stand-in's results of the external mode
"""),
("""            else:  # stuck: measuring for ever
                ev += [(0.0, 2, status(5, "measuring", 3))]
""",
"""            elif StandIn.plan == "external":  # running free: no end, segments counted, total 0
                ev += [(0.0, 2, dict(status(5, "measuring", 3, total=0), kind="external"))]
            else:  # stuck: measuring for ever
                ev += [(0.0, 2, status(5, "measuring", 3))]
"""),
("""                              "output": {"rate": 48000, "channels": 2}})
""",
"""                              "output": {"rate": 48000, "channels": 2},
                              "fra_out": {"outputs": StandIn.shared, "playing": False, "shared": {}}})
"""),
("""server.shutdown()
""",
"""print("no output ticked on the FRA page")
StandIn.mode, StandIn.plan, StandIn.t0, StandIn.shared = "simple", "complete", None, 0
StandIn.phase = "complete"
for name in ("rest_fra_example.py", "rest_fra_progress_example.py"):
    StandIn.posts.clear()
    r = run_example(name, "--no-show")
    starts = [m for m in StandIn.posts if m.get("type") == "fra" and m.get("action") == "start"]
    check(f"{name}: refused, exit code 1, no start sent", r.returncode == 1 and not starts, (r.returncode, starts))
    check(f"{name}: the reason said", "no output is ticked on the FRA page" in r.stderr, r.stderr.strip())
    check(f"{name}: its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
          StandIn.posts[-1] if StandIn.posts else None)
StandIn.posts.clear()
r = run_example("rest_fra_example.py", "--outputs", "2", "--no-show")
starts = [m for m in StandIn.posts if m.get("type") == "fra" and m.get("action") == "start"]
check("with --outputs 2 the run starts with that mask and completes", r.returncode == 0 and starts and
      starts[-1].get("outputs") == 2, (r.returncode, starts[-1:] if starts else None))

print("a run that turns out external")
StandIn.shared, StandIn.external = 1, True
r = run_example("rest_fra_example.py", "--no-show")
check("rest_fra_example.py: an external result ends it with exit code 2, not plotted",
      r.returncode == 2 and "external mode" in r.stderr and "Traceback" not in r.stderr, r.stderr.strip())
StandIn.external = False
StandIn.mode, StandIn.plan, StandIn.t0 = "timeline", "external", None
StandIn.posts.clear()
r = run_example("rest_fra_progress_example.py", "--no-show")
check("rest_fra_progress_example.py: a status of the kind external cancels the run, exit code 2",
      r.returncode == 2 and {"type": "fra", "action": "cancel"} in StandIn.posts and "external mode" in r.stderr,
      (r.returncode, r.stderr.strip()))
check("its last message asks for no views", StandIn.posts and StandIn.posts[-1] == NO_VIEWS,
      StandIn.posts[-1] if StandIn.posts else None)

server.shutdown()
"""),
]
for a, b in subs:
    assert t.count(a) == 1, a[:60]
    t = t.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
print("ok")
