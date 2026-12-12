"""input_controls_checks.cpp: the engine input linked to an output monitor, to another program's stream, and to a linked
source without a device (the wrong_source change). Argument: the path of input_controls_checks.cpp."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]); b = p.read_bytes(); crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
anchor = '    std::printf("pw-dump outputs the engine cannot use\\n");\n'
block = r'''    // PipeWire moved the engine's capture stream to an output's monitor (the Linux test machine, after the microphone's
    // route became unavailable): told as that, not as a dump without input routes.
    std::printf("pw-dump: the engine's input linked to something that is not a source\n");
    {
        std::string base = text;
        base.replace(base.find("default.audio.source"), std::strlen("default.audio.source"), "unused.desktop.source");
        const std::string ends = R"json(,
          {"id":80,"type":"PipeWire:Interface:Client","info":{"props":{"application.process.id":"4321"}}},
          {"id":81,"type":"PipeWire:Interface:Node","info":{"props":{"media.class":"Stream/Input/Audio","client.id":80}}})json";
        struct Linked {
            const char* node;
            int from;
            const char* klass;
            const char* phrase;
        };
        const Linked cases[] = {
            {R"json(,{"id":47,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"alsa_output.pci-0000_00_1f.3.analog-stereo","node.description":"Built-in Audio Analog Stereo","media.class":"Audio/Sink","device.id":42,"card.profile.device":6}}})json",
             47, "Audio/Sink", "links the engine's capture stream to the monitor of the output Built-in Audio Analog Stereo"},
            {R"json(,{"id":90,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"player.stream","node.description":"A player","media.class":"Stream/Output/Audio"}}})json",
             90, "Stream/Output/Audio", "links the engine's capture stream to A player (Stream/Output/Audio), not to a source"},
        };
        for (const Linked& k : cases) {
            std::string g = base;
            char link[160];
            std::snprintf(link, sizeof(link),
                          R"json(,{"type":"PipeWire:Interface:Link","info":{"state":"active","output-node-id":%d,"input-node-id":81}})json",
                          k.from);
            g.insert(g.rfind(']'), std::string(k.node) + ends + link);
            PwInfo q;
            char why[200];
            check("refused", pw_parse(g.data(), g.size(), &q, why, sizeof(why), 4321) ? 1 : 0, 0, 0);
            check("told as not a source", q.wrong_source ? 1 : 0, 1, 0);
            check_text("the linked node's class", q.linked_class, k.klass);
            check_has("its phrase", why, k.phrase);
        }
        // A linked source without a device: the message names it as linked, not as the desktop's default.
        std::string g = base;
        g.insert(g.rfind(']'),
                 std::string(R"json(,{"id":91,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"virtual.mic","media.class":"Audio/Source/Virtual"}}})json") +
                     ends + R"json(,{"type":"PipeWire:Interface:Link","info":{"state":"active","output-node-id":91,"input-node-id":81}})json");
        PwInfo q;
        char why[200];
        check("a linked source without a device: refused", pw_parse(g.data(), g.size(), &q, why, sizeof(why), 4321) ? 1 : 0,
              0, 0);
        check("a virtual source is a source", q.wrong_source ? 1 : 0, 0, 0);
        check_has("named as the linked source", why,
                  "gives the source virtual.mic linked to the engine's capture stream no device");
    }

'''
assert s.count(anchor) == 1
s = s.replace(anchor, block + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8")); print("checks added")
