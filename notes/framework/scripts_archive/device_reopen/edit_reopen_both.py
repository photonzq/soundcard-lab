r"""Case A of plan Section 61.5, the user's choice, with its two small fixes: when both streams are lost, the Settings
dialog shows one button, "Reopen input and output", in place of Reopen input and Reopen output, asks as the input's
does, and sends the input's request and then the output's (the input's alone on an ASIO driver, whose input request
reopens both directions); the gateway no longer asks for the sources' status (code 43) while the output is lost or
failed, and on such a loss turns its tones and sources off once, those that played with the message "stopped: the
output device was lost" (gen_output_lost; gw_output_gone). The page check and gen_check hold it; interfaces.md's
paragraphs on the lost device and on the dialog's buttons say it.

Edits frontend/web/settings.js, gateway/src/gw.h, gw_core.cpp, generator.cpp, modules.h, gateway/checks/gen_check.cpp,
frontend/checks/page_logic_check.js, settings_check.js and notes/framework/interfaces.md. Idempotent: an insertion checks
for its new text first, a replacement for its old text first; a paragraph is joined, changed and wrapped again. Files
keep their line endings.

Usage: python edit_reopen_both.py <repository root>"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fft_neon"))
from notes_section158 import wrap  # noqa: E402

root = Path(sys.argv[1])


class Doc:
    def __init__(self, rel):
        self.rel = rel
        self.path = root / rel
        raw = self.path.read_bytes().decode("utf-8")
        self.crlf = "\r\n" in raw
        self.text = raw.replace("\r\n", "\n")

    def replace(self, old, new, what):
        if new in self.text:
            print(f"{self.rel}: {what}: made already")
        elif self.text.count(old) == 1:
            self.text = self.text.replace(old, new)
            print(f"{self.rel}: {what}")
        else:
            raise SystemExit(f"{self.rel}: {what}: the old text is there {self.text.count(old)} times")

    def paragraph(self, start_text, old, new, what, rest=""):
        """The paragraph that begins with start_text, joined, `old` replaced by `new`, wrapped again."""
        if new in " ".join(self.text.split()):
            print(f"{self.rel}: {what}: made already")
            return
        start = self.text.find(start_text)
        if start < 0:
            raise SystemExit(f"{self.rel}: {what}: the paragraph is not there")
        end = self.text.find("\n\n", start)
        par = " ".join(self.text[start:end].split())
        if par.count(old) != 1:
            raise SystemExit(f"{self.rel}: {what}: the paragraph holds the old text {par.count(old)} times")
        self.text = self.text[:start] + wrap(par.replace(old, new), rest=rest) + self.text[end:]
        print(f"{self.rel}: {what}")

    def save(self):
        self.path.write_bytes((self.text.replace("\n", "\r\n") if self.crlf else self.text).encode("utf-8"))


# ---- the Settings dialog ---------------------------------------------------------------------------------------------
s = Doc("frontend/web/settings.js")
s.replace(
    '                nItem("Reopen input and Reopen output open it again after its device was unplugged or failed, with " +\n'
    '                      "the device and the mode shown.") +\n',
    '                nItem("Reopen input and Reopen output open it again after its device was unplugged or failed, with " +\n'
    '                      "the device and the mode shown.") +\n'
    '                nItem("When both were lost, one button, Reopen input and output, opens the input and then the " +\n'
    '                      "output again.") +\n',
    "the dialog's note on the one button")
s.replace(
    "            '<button type=\"button\" id=\"out-reopen\" disabled>Open output</button></div>' +\n",
    "            '<button type=\"button\" id=\"out-reopen\" disabled>Open output</button>' +\n"
    "            '<button type=\"button\" id=\"both-reopen\" hidden disabled>Reopen input and output</button></div>' +\n",
    "the one button in the markup")
s.replace(
    '        showReopen($("in-reopen"), m.input, dv.inputs, "input");\n'
    '        showReopen($("out-reopen"), m.output, dv.outputs, "output");\n',
    '        showReopen($("in-reopen"), m.input, dv.inputs, "input");\n'
    '        showReopen($("out-reopen"), m.output, dv.outputs, "output");\n'
    '        // both streams lost (plan Section 61.5, case A, the user\'s choice): one button reopens both, in place of the\n'
    '        // two, whatever devices they were on\n'
    '        const bothLost = streamGone(m.input) && streamGone(m.output);\n'
    '        put($("both-reopen"), "hidden", !bothLost);\n'
    '        put($("both-reopen"), "disabled", !bothLost);\n'
    '        put($("in-reopen"), "hidden", bothLost);\n'
    '        put($("out-reopen"), "hidden", bothLost);\n',
    "the one button shown while both are lost")
s.replace(
    '                          "out-buffer", "dev-refresh", "in-reopen", "out-reopen"]) put($(id), "disabled", true);\n',
    '                          "out-buffer", "dev-refresh", "in-reopen", "out-reopen", "both-reopen"])\n'
    '            put($(id), "disabled", true);\n',
    "the one button off while the connection is lost")
s.replace(
    '        $("out-reopen").addEventListener("click", () => send(Object.assign({type: "output"}, selectedOutput("device")),\n'
    '                                                             "output"));\n',
    '        $("out-reopen").addEventListener("click", () => send(Object.assign({type: "output"}, selectedOutput("device")),\n'
    '                                                             "output"));\n'
    '        // Both streams lost (plan Section 61.5): the input\'s request, then the output\'s, each with the device and the\n'
    '        // mode shown, as the two buttons send them (the gateway handles a page\'s messages in order); on an ASIO driver\n'
    '        // the input\'s request reopens both directions, so it goes alone.\n'
    '        $("both-reopen").addEventListener("click", () => {\n'
    '            if (state && state.input && state.output && !confirm(`Reopen the input (${state.input.device}) and the ` +\n'
    '                `output (${state.output.device})?\\n\\nThe results kept since the devices were lost (the scope, the ` +\n'
    '                "spectrum, the measurements and an FRA run) are replaced by new ones: save what you need first."))\n'
    '                return;\n'
    '            const input = selectedInput();\n'
    '            send(Object.assign({type: "input"}, input), "input");\n'
    '            if (input.action !== "asio") send(Object.assign({type: "output"}, selectedOutput("device")), "output");\n'
    '        });\n',
    "the one button's request")
s.save()

# ---- the gateway -----------------------------------------------------------------------------------------------------
h = Doc("gateway/src/gw.h")
h.replace("int gw_output_slot();\n",
          "int gw_output_slot();\n"
          "// Whether the output's stream is lost or failed (plan Sections 61 and 61.5), its slot open in that state.\n"
          "bool gw_output_gone();\n",
          "gw_output_gone declared")
h.save()

c = Doc("gateway/src/gw_core.cpp")
c.replace("int gw_output_slot() {\n",
          "// The output's stream lost or failed (plan Sections 61 and 61.5): its slot stays open in that state, with its\n"
          "// results, until the output is reopened.\n"
          "bool gw_output_gone() {\n"
          "    const int slot = gw_output_slot();\n"
          "    if (slot < 0) return false;\n"
          "    const uint32_t st = G->state.streams[slot].stream_state;\n"
          "    return st == ST_DEVICE_LOST || st == ST_ERROR;\n"
          "}\n\n"
          "int gw_output_slot() {\n",
          "gw_output_gone")
c.replace("    double t_retry = 0, t_state = 0, t_readout = 0, t_check = 0, t_sources = 0, t_avail = 0;\n",
          "    double t_retry = 0, t_state = 0, t_readout = 0, t_check = 0, t_sources = 0, t_avail = 0;\n"
          "    bool output_gone_seen = false;  // the output's loss already told to the generator (plan Section 61.5)\n",
          "the loss's flag")
c.replace("                    if (G->engine && t >= t_sources && gw_output_slot() >= 0) {\n"
          "                        t_sources = t + 1.0;\n"
          "                        gen_poll();\n"
          "                    }\n",
          "                    // A lost or failed output (plan Section 61.5): the engine dropped every tone and source, so\n"
          "                    // the generator's state says so once, and the sources' status is not asked for while it\n"
          "                    // lasts, since the engine refuses it until the output is reopened\n"
          "                    const bool out_gone = gw_output_gone();\n"
          "                    if (out_gone && !output_gone_seen) gen_output_lost();\n"
          "                    output_gone_seen = out_gone;\n"
          "                    if (G->engine && t >= t_sources && gw_output_slot() >= 0 && !out_gone) {\n"
          "                        t_sources = t + 1.0;\n"
          "                        gen_poll();\n"
          "                    }\n",
          "no status request while the output is lost; the generator told once")
c.replace(
    "        gw_set_status(text, \"error\",\n"
    "                      \"The engine keeps running with the results it had, so every result, log and snapshot can still be \"\n"
    "                      \"saved. Reconnect the device, then press Reopen input or Reopen output in Settings (the gear at \"\n"
    "                      \"the top right of any page), or choose another device there.\");\n",
    "        // the button that brings it back: one for both while both are lost (plan Section 61.5)\n"
    "        const std::string press = in_gone && out_gone ? \"Reopen input and output\"\n"
    "                                  : in_gone           ? \"Reopen input\"\n"
    "                                                      : \"Reopen output\";\n"
    "        gw_set_status(text, \"error\",\n"
    "                      \"The engine keeps running with the results it had, so every result, log and snapshot can still be \"\n"
    "                      \"saved. Reconnect the device, then press \" + press + \" in Settings (the gear at the top right \"\n"
    "                      \"of any page), or choose another device there.\");\n",
    "the status names the button that brings the stream back")
c.save()

g = Doc("gateway/src/generator.cpp")
g.replace("// The pass-through's settings, which a page changed from the engine's defaults, sent to an engine just found.\n",
          "// The output's device was lost or its stream failed (plan Section 61.5): the engine dropped every tone and source, so\n"
          "// none plays any more, and those that played say why; the filters stay, as after an engine lost.\n"
          "void gen_output_lost() {\n"
          "    const char* const why = \"stopped: the output device was lost\";\n"
          "    if (g_tone.on) g_tone.message = why;\n"
          "    for (GenTone& t : g_tones)\n"
          "        if (t.on) t.message = why;\n"
          "    for (GenSource& s : g_sources)\n"
          "        if (s.on) s.message = why;\n"
          "    outputs_off(false);\n"
          "    g_unsure_tones = g_unsure_sources = 0;  // nothing plays\n"
          "    G->state_dirty = true;\n"
          "}\n\n"
          "// The pass-through's settings, which a page changed from the engine's defaults, sent to an engine just found.\n",
          "gen_output_lost")
g.save()

mh = Doc("gateway/src/modules.h")
mh.replace("void gen_engine_lost();   // nothing plays any more\n",
           "void gen_engine_lost();   // nothing plays any more\n"
           "void gen_output_lost();   // the output's device lost: nothing plays, those that did say why\n",
           "gen_output_lost declared")
mh.save()

# ---- the checks ------------------------------------------------------------------------------------------------------
gc = Doc("gateway/checks/gen_check.cpp")
gc.replace("int main() {\n",
           "// 13. A lost output (framework_plan.md, Section 61.5): gw_output_gone follows the output stream's state, lost or\n"
           "// failed, which keeps the once-a-second status request from being sent; gen_output_lost turns the tones and\n"
           "// sources off, those that played with the message that says why, the others as they were.\n"
           "static void output_lost_checks() {\n"
           "    std::printf(\"13. A lost output\\n\");\n"
           "    gw_lock();\n"
           "    json_store_init(&G->store);\n"
           "    gen_init();\n"
           "    genfilter_init();\n"
           "    gw_set_command_hook(stand_in);\n"
           "    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });\n"
           "    StreamMap* in = new StreamMap();\n"
           "    in->rate = 48000;\n"
           "    in->channels = 2;\n"
           "    G->engine = fake;\n"
           "    G->stream = in;\n"
           "    set_output(1);\n"
           "    G->state.streams[1].stream_state = ST_RUNNING;\n"
           "    check_num(\"the output running: not gone (1 = gone)\", gw_output_gone() ? 1 : 0, 0, 0);\n"
           "    page_says(\"{\\\"type\\\": \\\"source\\\", \\\"slot\\\": 1, \\\"kind\\\": \\\"wave\\\", \\\"sub\\\": 0, \\\"freq\\\": 1000, \"\n"
           "              \"\\\"level_db\\\": -20, \\\"duty\\\": 0.5, \\\"channels\\\": 1, \\\"on\\\": true}\");\n"
           "    check_num(\"a source switched on (1 = on)\", gen_source_data(1)->on ? 1 : 0, 1, 0);\n"
           "    const std::string other = gen_source_data(2)->message;\n"
           "    G->state.streams[1].stream_state = ST_DEVICE_LOST;\n"
           "    check_num(\"its device lost: gone (1 = gone)\", gw_output_gone() ? 1 : 0, 1, 0);\n"
           "    gen_output_lost();\n"
           "    check_num(\"  the source turned off (1 = on)\", gen_source_data(1)->on ? 1 : 0, 0, 0);\n"
           "    check_text(\"  its message\", gen_source_data(1)->message, \"stopped: the output device was lost\");\n"
           "    check_text(\"  a source that was off keeps its message\", gen_source_data(2)->message, other);\n"
           "    G->state.streams[1].stream_state = ST_ERROR;\n"
           "    check_num(\"the stream failed: gone (1 = gone)\", gw_output_gone() ? 1 : 0, 1, 0);\n"
           "    G->state.streams[1].stream_state = ST_RUNNING;\n"
           "    check_num(\"reopened, running: not gone (1 = gone)\", gw_output_gone() ? 1 : 0, 0, 0);\n"
           "    G->have_state = false;\n"
           "    check_num(\"no state: not gone (1 = gone)\", gw_output_gone() ? 1 : 0, 0, 0);\n"
           "    gw_set_command_hook(nullptr);\n"
           "    G->engine.reset();\n"
           "    G->stream = nullptr;\n"
           "    gw_unlock();\n"
           "    delete in;\n"
           "}\n\n"
           "int main() {\n",
           "gen_check: the lost output's checks")
gc.replace("    knob_step_checks();\n", "    knob_step_checks();\n    output_lost_checks();\n", "gen_check: run them")
gc.save()

pl = Doc("frontend/checks/page_logic_check.js")
pl.replace(
    'check("Reopen: disabled again once both run (1 = yes)",\n'
    '      elements["in-reopen"].disabled === true && elements["out-reopen"].disabled === true ? 1 : 0, 1, 0);\n',
    'check("Reopen: disabled again once both run (1 = yes)",\n'
    '      elements["in-reopen"].disabled === true && elements["out-reopen"].disabled === true ? 1 : 0, 1, 0);\n'
    '// both lost (plan Section 61.5): one button, Reopen input and output, in place of the two; it asks as the input\'s\n'
    '// does and sends the input\'s request, then the output\'s\n'
    'const lostBoth = JSON.parse(JSON.stringify(state0));\n'
    'lostBoth.input.state = "device lost";\n'
    'lostBoth.output.state = "device lost";\n'
    'deliver(JSON.stringify(lostBoth));\n'
    'check("both lost: one button shown and enabled, the two hidden (1 = yes)",\n'
    '      elements["both-reopen"].hidden === false && elements["both-reopen"].disabled === false &&\n'
    '      elements["in-reopen"].hidden === true && elements["out-reopen"].hidden === true ? 1 : 0, 1, 0);\n'
    'nReopen = sent.length;\n'
    'const qBoth = confirms.length;\n'
    'fire("both-reopen");\n'
    'const reBoth = sent.slice(nReopen).filter(m => m.type === "input" || m.type === "output");\n'
    'check("  it asks first, saying the kept results are replaced (1 = yes)",\n'
    '      confirms.length === qBoth + 1 && /save what you need first/.test(confirms[qBoth]) ? 1 : 0, 1, 0);\n'
    'check("  then sends the input\'s request and the output\'s, in that order (1 = yes)",\n'
    '      reBoth.length === 2 && reBoth[0].type === "input" && reBoth[0].device === elements["in-device"].value &&\n'
    '      reBoth[1].type === "output" && reBoth[1].device === elements["out-device"].value ? 1 : 0, 1, 0);\n'
    'deliver(JSON.stringify(state0));\n'
    'check("  both running again: the two buttons back, the one hidden (1 = yes)",\n'
    '      elements["both-reopen"].hidden === true && elements["in-reopen"].hidden === false &&\n'
    '      elements["out-reopen"].hidden === false ? 1 : 0, 1, 0);\n',
    "page check: the one button")
pl.save()

sc = Doc("frontend/checks/settings_check.js")
sc.replace('                 "hdr-wfgl", "shutdown",\n', '                 "hdr-wfgl", "shutdown", "both-reopen",\n',
           "settings check: the one button in the markup")
sc.save()

# ---- interfaces.md ---------------------------------------------------------------------------------------------------
itf = Doc("notes/framework/interfaces.md")
itf.paragraph(
    "The gateway's status, which every page shows in its header, is then at the level `error` and names the device:",
    "after a loss the input's asks first, since the results kept are replaced.",
    "after a loss the input's asks first, since the results kept are replaced. While both streams are \"device lost\" "
    "or \"error\", one button, \"Reopen input and output\", takes the place of the two (plan Section 61.5, whatever "
    "devices they were on): it asks as the input's does and sends the input's message and then the output's, or the "
    "input's alone on an ASIO driver, whose input request reopens both directions. While the output is lost or failed "
    "the gateway does not ask for the sources' status (code 43), which the engine refuses then, and when the loss "
    "comes it turns its tones and sources off once, those that played with the message \"stopped: the output device "
    "was lost\", since the engine has dropped them.",
    "the lost device's paragraph")
itf.paragraph(
    "side under it (`framework_plan.md`, Section 110.20):",
    "Then Refresh the device list, Open input or Reopen input, and Open output or Reopen output; under them",
    "Then Refresh the device list, Open input or Reopen input, and Open output or Reopen output, or in their place "
    "Reopen input and output while both streams are lost; under them",
    "the dialog's buttons")
itf.save()
