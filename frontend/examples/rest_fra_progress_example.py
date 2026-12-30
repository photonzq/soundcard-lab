"""Measures a frequency response over the sound-card instrument's REST routes as rest_fra_example.py does, and shows the
run's progress while it measures: the run's phase and its count of points as the status changes, and each point's
frequency, gain and phase as soon as a partial result brings it (notes/framework/interfaces.md, Sections 8, 13 and 39).
At the end it prints the points, draws the gain and the phase and, with --save, writes every row to a CSV file, as
rest_fra_example.py does, whose routes, arguments, CSV and plot it uses: keep it beside that file.

    python rest_fra_progress_example.py [the arguments of rest_fra_example.py]

How it follows the run:

- the answer to the views message that asks for the view "fra" gives, under `sequences`, the newest sequence number of
  each name the program's page keeps; a status or a result after those is new;
- the start is sent without wait=, so that its answer comes as soon as the engine has taken the run, with the FRA's
  reply among its messages: the run's number and its count of points;
- then, until the run ends or --timeout passes, GET /api/v1/traces/fra_status?after=N&wait=0.5 waits up to half a
  second for a newer status, and GET /api/v1/traces/fra_result?after=M takes a newer result if one has come. While
  the run measures, each result is partial and holds every point measured so far; the points not printed yet are
  printed. A status or a result of another run is passed over;
- a route keeps only the newest message under its name, so a status in between two requests can be missed, never a
  point: each partial result holds all the points before it;
- once the status says complete, the final result (not partial) is taken and reported.

Ctrl-C cancels the run. Exit code 0 for a complete run, 2 for a run that ended without a result, 1 for an error (a
timeout among them: the run is then cancelled). A program that needs no progress can send the start with wait=S and
have the answer once the run has ended, as rest_fra_example.py does.

It needs Python 3.9 or later with NumPy and Matplotlib; the HTTP requests use the standard library alone."""
import time

import rest_fra_example as fra  # beside this file: the routes, the arguments, the CSV and the plot


def point_text(result, i, total):
    f, gain, phase = (fra.row(result, k) for k in (fra.ROW_FREQ, fra.ROW_GAIN, fra.ROW_PHASE))
    return f"point {i + 1} of {total}: {f[i]:.2f} Hz, {gain[i]:.2f} dB, {phase[i]:.1f} deg"


def follow(gw, args, run, total, sequences):
    """Prints the run's status and points until it ends; returns its last status and its final result, if one came,
    with the sequence number of the newest result read."""
    s_seq, r_seq = sequences.get("fra_status", 0), sequences.get("fra_result", 0)
    t_end = time.monotonic() + args.timeout
    status, final, shown, last = None, None, 0, None
    while True:
        if time.monotonic() > t_end:
            gw.message(type="fra", action="cancel")
            raise RuntimeError(f"run {run} had not ended after {args.timeout:g} s: cancelled")
        got = gw.trace("fra_status", after=s_seq, wait=0.5)  # up to half a second for a newer status
        if got is not None:
            s_seq, st = got
            if st.get("run") == run:
                if st.get("kind") == "external":  # the FRA page's outputs unticked between the check and the start
                    gw.message(type="fra", action="cancel")
                    raise fra.RunEnded(f"run {run} ran in the FRA's external mode, with no output ticked: cancelled")
                status = st
                now = (st.get("phase"), st.get("done"))
                if now != last and now[0] not in fra.END_STATES:  # the end is printed with its message after
                    print(f"run {run}: {st.get('phase')}, {st.get('done', 0)} of {st.get('total', total)} points")
                    last = now
        got = gw.trace("fra_result", after=r_seq)  # a newer result, if one has come
        if got is not None:
            r_seq, res = got
            if res.get("run") == run:
                n = len((res.get("rows") or [[]])[0])
                for i in range(shown, n):
                    print(point_text(res, i, total))
                shown = max(shown, n)
                if not res.get("partial"):
                    final = res
        if status is not None and status.get("phase") in fra.END_STATES:
            return status, final, r_seq, shown


def measure(gw, args):
    try:
        return measure_views_on(gw, args)
    finally:
        fra.views_off(gw)


def measure_views_on(gw, args):
    state, views = fra.prepare(gw, args)
    print(f"measuring {args.points} points from {args.low:g} to {args.high:g} Hz at {args.dbfs:g} dBFS "
          f"{fra.on_output(args)}")
    reply = fra.fra_reply(gw.message(**fra.start_message(args)))  # no wait=: answered once the engine took it
    run, total = reply["run"], reply.get("total", args.points)
    try:
        status, final, r_seq, shown = follow(gw, args, run, total, views.get("sequences") or {})
    except KeyboardInterrupt:
        gw.message(type="fra", action="cancel")
        raise fra.RunEnded("cancelled from the keyboard")
    print(f"run {run}: {status.get('phase')} ({status.get('message')})")
    if status.get("phase") != "complete":
        raise fra.RunEnded(f"the run ended {status.get('phase')}: {status.get('message')}")
    # the final result may come just after the status that says complete
    for _ in range(10):
        if final is not None:
            n = len((final.get("rows") or [[]])[0])
            for i in range(shown, n):
                print(point_text(final, i, total))
            return state, fra.not_external(final)
        got = gw.trace("fra_result", after=r_seq, wait=1.0)
        if got is not None:
            r_seq, res = got
            if res.get("run") == run and not res.get("partial"):
                final = res
    raise RuntimeError(f"no result of run {run}")


if __name__ == "__main__":
    fra.run(measure, "rest_fra_progress_example", __doc__.split("\n\n")[0])
