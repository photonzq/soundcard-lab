"""gateway.py: the recorder control gets the streams' rate and channels (for the size estimate), and the gateway exports
the recordings it started when they end, about once a second."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "gateway.py"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep('''        self.recordings = Recordings()  # the recorder processes (scm_client.recordings, interfaces.md Section 15.5)''',
    '''        # the recorder processes (scm_client.recordings, interfaces.md Section 15.5), with the streams' formats for the
        # Record panel's size estimate
        self.recordings = Recordings(streams=self._stream_formats)''')
rep('''    def _output_slot(self):''', '''    def _stream_formats(self):
        """Rate and channels of the engine's first input and output stream, for the Record panel's size estimate."""
        out = {}
        for name, slot in (("input", self._input_slot), ("output", self._output_slot)):
            i, s = slot()
            if i is not None:
                out[name] = {"rate": int(s["sample_rate"]), "channels": int(s["channels"])}
        return out

    def _output_slot(self):''')
rep('''        t_retry = t_state = t_readout = t_check = t_sources = t_out = t_fra = 0.0''',
    '''        t_retry = t_state = t_readout = t_check = t_sources = t_out = t_fra = t_rec = 0.0''')
rep('''            if self.recordings.changed:  # a recording registered, failed to start or was exported''',
    '''            if self.recordings.watch and t >= t_rec:  # recordings started here with an export: export those that ended
                t_rec = t + 1.0
                self._spawn(self.recordings.export_ended())
            if self.recordings.changed:  # a recording registered, failed to start or was exported''')
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("gateway.py: stream formats for the estimate, exports of ended recordings")
