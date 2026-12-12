"""The input's controls: an engine input that PipeWire has connected to something other than a microphone's source
(the monitor of an output, after the microphone's route became unavailable) is told as such, with the new source
status 7, wrong_source; and pw-dump's messages name the source linked to the engine's capture stream as that, not as
"the default source". Engine (input_controls.h, pw_parse.h/.cpp, alsa_input_controls.cpp) and gateway
(input_controls.cpp). Argument: the repository root. Stops if a passage is not found exactly once.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: passage not found once: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("engine/src/input_controls.h", [
    ("    SRC_NOT_APPLIED = 6, // a setting was sent but did not take (read back differs)\n",
     "    SRC_NOT_APPLIED = 6, // a setting was sent but did not take (read back differs)\n"
     "    SRC_WRONG_SOURCE = 7,  // PipeWire connects the engine's input to something that is not a microphone's source\n"),
])

edit("engine/src/pw_parse.h", [
    ("    int active;             // the index into routes of the route in use, -1 when none\n};",
     "    int active;             // the index into routes of the route in use, -1 when none\n"
     "    // The engine's capture stream is linked to a node that is not a source (for example an output's monitor):\n"
     "    // pw_parse then returns false, with the node's name, class and description here.\n"
     "    bool wrong_source;\n"
     "    char linked_name[128];\n"
     "    char linked_class[48];         // media.class, for example \"Audio/Sink\" (its monitor)\n"
     "    char linked_description[128];  // node.description, for example \"Built-in Audio Analog Stereo\"\n"
     "};"),
])

edit("engine/src/pw_parse.cpp", [
    # what the source is called in the messages: found through the link, or the desktop's default
    ("""    if (node == nullptr) {
        std::snprintf(problem, pn, "names the default source %s, which is not among its nodes", source);
        yyjson_doc_free(doc);
        return false;
    }
    put(out->node_name, sizeof(out->node_name), source);""",
     """    if (node == nullptr) {
        if (linked >= 0)
            std::snprintf(problem, pn, "does not list the node %d linked to the engine's capture stream", linked);
        else
            std::snprintf(problem, pn, "names the default source %s, which is not among its nodes", source);
        yyjson_doc_free(doc);
        return false;
    }
    // The node the engine's capture stream is linked to must be a source; PipeWire falls back to an output's monitor
    // when the microphone's source has no available route.
    if (linked >= 0) {
        yyjson_val* lp = path(node, "info", "props");
        const char* cls = str_of(lp, "media.class");
        if (cls == nullptr || std::strncmp(cls, "Audio/Source", 12) != 0) {
            out->wrong_source = true;
            put(out->linked_name, sizeof(out->linked_name), source);
            put(out->linked_class, sizeof(out->linked_class), cls != nullptr ? cls : "no class");
            const char* desc = str_of(lp, "node.description");
            put(out->linked_description, sizeof(out->linked_description), desc != nullptr ? desc : source);
            if (cls != nullptr && std::strcmp(cls, "Audio/Sink") == 0)
                std::snprintf(problem, pn, "links the engine's capture stream to the monitor of the output %s",
                              out->linked_description);
            else
                std::snprintf(problem, pn, "links the engine's capture stream to %s (%s), not to a source",
                              out->linked_description, out->linked_class);
            yyjson_doc_free(doc);
            return false;
        }
    }
    char words[200];
    if (linked >= 0)
        std::snprintf(words, sizeof(words), "the source %s linked to the engine's capture stream", source);
    else
        std::snprintf(words, sizeof(words), "the default source %s", source);
    put(out->node_name, sizeof(out->node_name), source);"""),
    ("""        std::snprintf(problem, pn, "gives the default source %s no device (not a card's input)", source);""",
     """        std::snprintf(problem, pn, "gives %s no device (not a card's input)", words);"""),
    ("""        std::snprintf(problem, pn, "does not list the device %d of the default source %s", out->device_id, source);""",
     """        std::snprintf(problem, pn, "does not list the device %d of %s", out->device_id, words);"""),
    ("""        std::snprintf(problem, pn, "lists no input route for the default source %s", source);""",
     """        std::snprintf(problem, pn, "lists no input route for %s", words);"""),
])

edit("engine/src/alsa_input_controls.cpp", [
    ("""    if (o.status == SRC_OK) {
        g.pw_ok = true;
        set_status(kSourcePipeWire, SRC_OK, "pw-dump", "");
        return g.pw.card;
    }
    int first = -1;""",
     """    if (o.status == SRC_OK) {
        g.pw_ok = true;
        set_status(kSourcePipeWire, SRC_OK, "pw-dump", "");
        return g.pw.card;
    }
    if (g.pw.wrong_source) {
        // Not a fault of the tool: PipeWire records something other than a microphone for the engine. The card's
        // gains do not act on that, so none are shown as the input's.
        char msg[448];
        if (std::strcmp(g.pw.linked_class, "Audio/Sink") == 0)
            std::snprintf(msg, sizeof(msg),
                          "PipeWire has connected the engine's input to the monitor of the output %s, so the program "
                          "records that output's playback, not a microphone, and shows no input gains. This happens when "
                          "the microphone's source has no available route, or when the monitor is chosen as the input. "
                          "Choose an available microphone or plug one in; the program follows when one is connected.",
                          g.pw.linked_description);
        else
            std::snprintf(msg, sizeof(msg),
                          "PipeWire has connected the engine's input to %s (%s), which is not a microphone's source, so "
                          "the program records that and shows no input gains. Connect the input to a microphone in the "
                          "desktop's sound settings, or reopen the input.",
                          g.pw.linked_description, g.pw.linked_class);
        set_status(kSourcePipeWire, SRC_WRONG_SOURCE, "pw-dump", msg);
        return -1;
    }
    int first = -1;"""),
    ("""    if (shared) {
        if (g.pw_ok && g.pw.active >= 0)
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s", g.pw.routes[g.pw.active].description);
        add_pipewire_record();
    }""",
     """    if (shared) {
        if (g.pw_ok && g.pw.active >= 0)
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s", g.pw.routes[g.pw.active].description);
        else if (!g.pw_ok && g.pw.wrong_source)
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s%s, not a microphone",
                          std::strcmp(g.pw.linked_class, "Audio/Sink") == 0 ? "the monitor of " : "",
                          g.pw.linked_description);
        add_pipewire_record();
    }"""),
])

edit("gateway/src/input_controls.cpp", [
    ('        case SRC_NOT_APPLIED: return "not_applied";\n',
     '        case SRC_NOT_APPLIED: return "not_applied";\n        case SRC_WRONG_SOURCE: return "wrong_source";\n'),
])

# Applied by hand afterwards, in engine/apps/engine_main.cpp: the five-second refresh also reruns PipeWire's tools while
# the status is SRC_WRONG_SOURCE, so that the engine follows when PipeWire connects a microphone again.
# Also by hand: gateway/checks/input_controls_check.cpp checks the source status words for codes 0 to 7, wrong_source
# included.
