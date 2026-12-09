r"""frontend/gateway.py: the rows of the Generator page's diagram (interfaces.md, Section 25.4 and 25.5). The gateway
keeps the rows the user added, shows besides them every slot that plays or has a filter, and takes the page message
{type: "generator_rows", action: "add" | "remove" | "convert"}: add takes a free tone slot, then a free source slot;
remove stops the slot, switches its filter off (code 96) and hides the row; convert moves a row between a tone slot
and a source slot with its settings and its filter. The state's field "generator" gains rows, added and
engine_slots. Keeps line endings. Usage: python genrows_gateway.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/gateway.py"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""        self.gf_bits = None
        self.gf_views = {}
        self.fra_polling = False
""", """        self.gf_bits = None
        self.gf_views = {}
        # The rows of the Generator page's diagram (interfaces.md, Section 25.5): the slots the user added, in order.
        # The tone generator and the FRA excitation are always shown; so is every slot that plays or has a filter.
        self.gen_added = []
        self.fra_polling = False
"""),
("""             "filter": self._filter_state(), "generator": self._gf_state(),
""", """             "filter": self._filter_state(), "generator": self._gen_state(),
"""),
("""        return {"filters": filters, "filter_messages": dict(self.gf_messages)}

""", """        return {"filters": filters, "filter_messages": dict(self.gf_messages)}

    # ---- the rows of the Generator page (interfaces.md, Section 25.5) ----------------------------------------------

    def _slot_plays(self, slot):
        if slot == "tone0":
            return bool(self.tone["on"])
        if slot == "fra":
            return self.fra_phase in ("aligning", "measuring")
        k = int(slot[-1])
        if slot.startswith("tone"):
            return bool(self.tones[k - 1]["on"])
        return bool(self.sources[k]["on"] or self.source_playing >> k & 1)

    def _slot_filtered(self, slot):
        \"\"\"Whether a slot has a filter: one the gateway applied, or one the engine reports (code 43) that the gateway
        does not know, such as one loaded before the gateway started.\"\"\"
        return slot in self.gf or (self.gf_bits is not None and bool(self.gf_bits >> GF.SLOTS[slot] & 1))

    def _gen_rows(self):
        \"\"\"The rows shown, as slot names: the tone generator, the rows added in their order, every other slot that
        plays or has a filter (so that nothing plays unseen), and the FRA excitation last.\"\"\"
        shown = ["tone0"] + [s for s in self.gen_added if s not in ("tone0", "fra")]
        for slot in GF.SLOTS:
            if slot not in shown and slot != "fra" and (self._slot_plays(slot) or self._slot_filtered(slot)):
                shown.append(slot)
        return shown + ["fra"]

    def _gen_state(self):
        \"\"\"The state's field "generator": the filters (Section 25.4) and the rows (Section 25.5).\"\"\"
        out = self._gf_state()
        out["rows"] = self._gen_rows()
        out["added"] = list(self.gen_added)
        out["engine_slots"] = (None if self.gf_bits is None else
                               [s for s, f in GF.SLOTS.items() if self.gf_bits >> f & 1])
        return out

    def _gen_free(self, kind):
        \"\"\"The first slot of a kind ("tone": tones 1 to 3, "source": sources 0 to 7) that no row shows.\"\"\"
        shown = self._gen_rows()
        names = [f"tone{k}" for k in (1, 2, 3)] if kind == "tone" else [f"source{k}" for k in range(SOURCE_SLOTS)]
        return next((s for s in names if s not in shown), None)

    async def _gen_stop(self, slot):
        \"\"\"Stop what plays in a tone or source slot; True when it no longer plays.\"\"\"
        k = int(slot[-1])
        if slot.startswith("tone"):
            if self.tones[k - 1]["on"]:
                await self._extra_tone({"index": k, "on": False})
            return not self.tones[k - 1]["on"]
        s = self.sources[k]
        if s["on"] or self.source_playing >> k & 1:
            if self.engine is None:
                s["on"] = False
            else:
                await self._source({"slot": k, "on": False})
            if not s["on"]:
                self.source_playing &= ~(1 << k)  # not shown as playing until the next status says otherwise
        return not self._slot_plays(slot)

    async def _gen_start(self, slot):
        k = int(slot[-1])
        if slot.startswith("tone"):
            await self._extra_tone({"index": k, "on": True})
        else:
            await self._source({"slot": k, "on": True})

    def _gen_say(self, slot, text):
        \"\"\"A row's reply where the diagram shows replies: the tone's or the source's message.\"\"\"
        k = int(slot[-1])
        if slot.startswith("tone"):
            (self.tone if k == 0 else self.tones[k - 1])["message"] = text
        elif slot.startswith("source"):
            self.sources[k]["message"] = text
        return text

    async def _gen_add(self):
        slot = self._gen_free("tone") or self._gen_free("source")
        if slot is None:
            return {"ok": False, "slot": None, "message": "every tone and source slot has a row"}
        self.gen_added.append(slot)
        return {"ok": True, "slot": slot, "message": ""}

    async def _gen_remove(self, slot):
        if slot not in GF.SLOTS or slot in ("tone0", "fra"):
            return {"ok": False, "slot": slot, "message": "the tone generator and the FRA excitation stay"}
        stopped = await self._gen_stop(slot)
        if self._slot_filtered(slot):
            await self._gf_off(slot)
        if slot in self.gen_added:
            self.gen_added.remove(slot)
        if not stopped or self._slot_filtered(slot):
            why = "it still plays" if not stopped else "its filter is still on"
            return {"ok": False, "slot": slot, "message": self._gen_say(slot, f"refused: {why}, so the row stays")}
        return {"ok": True, "slot": slot, "message": ""}

    async def _gen_convert(self, slot, kind):
        \"\"\"A row moved between a tone slot and a source slot in one step: the old slot stopped if it played, the
        settings that apply carried over (frequency, level, phase, outputs), the filter moved (applied to the new slot,
        switched off in the old), the new slot started if the old one played, and the row put in the old one's
        place. The old slot keeps its other settings for its next use.\"\"\"
        if slot not in GF.SLOTS or slot in ("tone0", "fra"):
            return {"ok": False, "from": slot, "slot": slot, "message": "this row has no choice of kind"}
        if kind != "sine" and kind not in L.SOURCE_KINDS:
            raise ValueError(f"no kind {kind!r}")
        to_tone = kind == "sine"
        if slot.startswith("tone") == to_tone:  # the slot already plays that kind of signal
            return {"ok": True, "from": slot, "slot": slot, "message": ""}
        new = self._gen_free("tone" if to_tone else "source")
        if new is None:
            what = "tone slot (tones 2 to 4)" if to_tone else "source slot (sources 1 to 8)"
            return {"ok": False, "from": slot, "slot": slot,
                    "message": self._gen_say(slot, f"refused: no free {what}; remove a row first")}
        was = self._slot_plays(slot)
        if was and not await self._gen_stop(slot):
            return {"ok": False, "from": slot, "slot": slot,
                    "message": self._gen_say(slot, "refused: it could not be stopped, so it was not moved")}
        k, j = int(slot[-1]), int(new[-1])
        if to_tone:
            s, tn = self.sources[k], self.tones[j - 1]
            tn.update(freq_hz=s["freq"], dbfs=s["level_db"], phase_deg=s["phase_deg"] % 360.0, channels=s["channels"])
        else:
            tn, s = self.tones[k - 1], self.sources[j]
            if s["kind"] != kind:  # the kind's own sub-kind starts at its default (white noise: Gaussian)
                s["sub"] = 1 if kind == "white" else 0
            s.update(kind=kind, freq=tn["freq_hz"], level_db=tn["dbfs"], phase_deg=tn["phase_deg"],
                     channels=tn["channels"])
        notes = []
        if slot in self.gf:
            msg = await self._gf_apply(new, self.gf[slot]["blocks"])
            if new not in self.gf or self.gf[new]["blocks"] != self.gf[slot]["blocks"]:
                notes.append(f"the filter was not moved ({msg})")
            await self._gf_off(slot)
        elif self._slot_filtered(slot):  # a filter the gateway does not know cannot be moved: switched off
            await self._gf_off(slot)
        if was:
            await self._gen_start(new)
        if slot in self.gen_added:
            self.gen_added[self.gen_added.index(slot)] = new
        else:
            self.gen_added.append(new)
        self._gen_say(slot, "")
        text = "; ".join(notes)
        if text:
            self._gen_say(new, text)
        return {"ok": True, "from": slot, "slot": new, "message": text}

    async def _gen_rows_message(self, m):
        \"\"\"Page message {type: "generator_rows", action: "add" | "remove" | "convert", slot, kind}; the answer
        {type: "generator_rows_reply", action, ok, slot (the row's slot after the action), from, message} goes to
        that page alone, which then opens the new row's settings, and every page sees the rows in the state.\"\"\"
        action = m.get("action")
        if action == "add":
            reply = await self._gen_add()
        elif action == "remove":
            reply = await self._gen_remove(m.get("slot"))
        elif action == "convert":
            reply = await self._gen_convert(m.get("slot"), m.get("kind"))
        else:
            raise ValueError(f"no generator_rows action {action!r}")
        self.state_dirty = True
        ws = m.get("_socket")
        await self._broadcast(json.dumps({"type": "generator_rows_reply", "action": action, **reply}),
                              sockets=[ws] if ws is not None else None)

"""),
("""        elif kind == "genfilter":
            await self._genfilter_message(m)
""", """        elif kind == "genfilter":
            await self._genfilter_message(m)
        elif kind == "generator_rows":
            await self._gen_rows_message(m)
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
