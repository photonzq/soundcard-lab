// Plain check runner for the command path (notes/framework/interfaces.md, Sections 4 to 6): the command ring with
// several clients, abandoned records, the client table, and tone changes applied by the render thread. Each check
// prints its value, reference, error and tolerance; the program returns 1 if any check fails.
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <new>
#include <thread>
#include <vector>

#include "command_ring.h"
#include "engine_dir.h"
#include "gen_commands.h"
#include "generator.h"

static int g_failures = 0;
static const double kPiD = 3.14159265358979323846;

static void check(const char* name, double value, double reference, double tolerance) {
    double error = std::fabs(value - reference);
    bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

static uint64_t now_ms() {
    return static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch())
            .count());
}

struct Block {
    void* p;
    uint64_t bytes;
};
static Block block_alloc(uint64_t bytes) {
    Block b = {::operator new(static_cast<size_t>(bytes), std::align_val_t(4096)), bytes};
    std::memset(b.p, 0, static_cast<size_t>(bytes));
    return b;
}
static void block_free(Block* b) { ::operator delete(b->p, std::align_val_t(4096)); }

static void check_layout() {
    std::printf("layout\n");
    check("command record (bytes)", sizeof(CommandRecord), 256, 0);
    check("client slot (bytes)", sizeof(ClientSlot), 64, 0);
    check("reserved count at offset 64", offsetof(CommandHeader, reserved_count), 64, 0);
    check("done count at offset 128", offsetof(CommandHeader, done_count), 128, 0);
    check("directory entry (bytes)", sizeof(EngineDirectory), 224, 0);
    check("directory: control mapping name at offset 32", offsetof(EngineDirectory, control_mapping), 32, 0);
}

// Two clients send commands at once; the engine thread executes them in order and doubles an integer argument.
static void check_ring() {
    std::printf("command ring, two clients and the engine\n");
    Block mem = block_alloc(command_total_bytes());
    CommandViews v;
    command_init(mem.p, mem.bytes, &v);
    const int per_client = 3000;
    std::atomic<int> stop{0};
    std::atomic<uint64_t> executed{0}, out_of_order{0};
    std::thread engine([&] {
        uint64_t since = 0, last = 0;
        bool first = true;
        while (stop.load() == 0) {
            uint64_t number = 0;
            while (CommandRecord* r = command_next(&v, now_ms(), 1000, &since, &number)) {
                if (!first && number != last + 1) out_of_order.fetch_add(1);
                first = false;
                last = number;
                r->results[0] = 2.0 * static_cast<double>(r->iargs[0]);
                std::snprintf(r->reply, sizeof(r->reply), "ok");
                command_finish(&v, r, number, CS_DONE);
                executed.fetch_add(1);
            }
            std::this_thread::yield();
        }
    });
    std::atomic<int> wrong{0}, timeouts{0};
    auto client = [&](int id) {
        int slot = command_claim_client(&v, 1000 + id, id ? "client b" : "client a");
        for (int k = 0; k < per_client; ++k) {
            CommandRecord proto = {};
            proto.code = CMD_PING;
            proto.iargs[0] = id * 100000 + k;
            uint64_t number;
            while (!command_submit(&v, static_cast<uint32_t>(slot), &proto, &number)) std::this_thread::yield();
            CommandRecord out = {};
            uint64_t t0 = now_ms();
            uint32_t st;
            while ((st = command_poll(&v, number, &out)) == CS_PENDING) {
                if (now_ms() - t0 > 2000) {
                    timeouts.fetch_add(1);
                    break;
                }
                std::this_thread::yield();
            }
            if (st != CS_DONE || out.results[0] != 2.0 * proto.iargs[0]) wrong.fetch_add(1);
        }
        command_release_client(&v, slot);
    };
    std::thread a(client, 0), b(client, 1);
    a.join();
    b.join();
    stop.store(1);
    engine.join();
    check("commands executed", static_cast<double>(executed.load()), 2.0 * per_client, 0);
    check("commands with a wrong or missing result", wrong.load(), 0, 0);
    check("commands that timed out", timeouts.load(), 0, 0);
    check("records executed out of order", static_cast<double>(out_of_order.load()), 0, 0);
    check("done count equals reserved count", static_cast<double>(v.hdr->done_count.load()),
          static_cast<double>(v.hdr->reserved_count.load()), 0);
    block_free(&mem);
}

// A client reserves a record and never writes it: the engine marks it abandoned and goes on with the next one.
static void check_abandoned() {
    std::printf("an abandoned record\n");
    Block mem = block_alloc(command_total_bytes());
    CommandViews v;
    command_init(mem.p, mem.bytes, &v);
    v.hdr->reserved_count.fetch_add(1);  // reserved, never written
    CommandRecord proto = {};
    proto.code = CMD_PING;
    uint64_t number;
    command_submit(&v, 0, &proto, &number);
    uint64_t since = 0, n = 0, t0 = now_ms();
    CommandRecord* r = nullptr;
    while (!r && now_ms() - t0 < 1000) {
        r = command_next(&v, now_ms(), 50, &since, &n);
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    check("the record after the abandoned one is executed", r != nullptr && n == 1, 1, 0);
    check("the abandoned record is marked", v.recs[0].status.load() == CS_ABANDONED, 1, 0);
    if (r) command_finish(&v, r, n, CS_DONE);
    block_free(&mem);
}

static void check_clients() {
    std::printf("client table\n");
    Block mem = block_alloc(command_total_bytes());
    CommandViews v;
    command_init(mem.p, mem.bytes, &v);
    int claimed = 0;
    for (uint32_t i = 0; i < kClientSlots; ++i) claimed += command_claim_client(&v, 1, "c") >= 0;
    check("all client slots can be claimed", claimed, kClientSlots, 0);
    check("one more claim is refused", command_claim_client(&v, 1, "c"), -1, 0);
    command_release_client(&v, 5);
    check("a released slot is claimed again", command_claim_client(&v, 1, "c"), 5, 0);
    block_free(&mem);
}

// Render in blocks of 480 frames, applying the queue at each block's first index, as output_render does.
static void render_blocks(GenCommandQueue* q, Generator* g, uint64_t* n, uint32_t blocks, std::vector<float>* out) {
    std::vector<float> buf(480);
    for (uint32_t b = 0; b < blocks; ++b) {
        gen_commands_apply(q, g, *n);
        gen_render(g, *n, 480, buf.data());
        out->insert(out->end(), buf.begin(), buf.end());
        *n += 480;
    }
}

static double largest_step(const std::vector<float>& x, size_t from, size_t to) {
    double m = 0;
    for (size_t i = from + 1; i < to; ++i) m = std::fmax(m, std::fabs(double{x[i]} - x[i - 1]));
    return m;
}

static double peak(const std::vector<float>& x, size_t from, size_t to) {
    double m = 0;
    for (size_t i = from; i < to; ++i) m = std::fmax(m, std::fabs(double{x[i]}));
    return m;
}

static int crossings(const std::vector<float>& x, size_t from, size_t to) {
    int c = 0;
    for (size_t i = from + 1; i < to; ++i) c += (x[i - 1] < 0) != (x[i] < 0);
    return c;
}

static void check_tones() {
    std::printf("tone changes applied by the render thread\n");
    const uint32_t fs = 48000;
    Generator g;
    gen_init(&g, 1, fs);
    GenCommandQueue q;
    gen_commands_init(&q, 480);  // 10 ms ramps
    uint64_t n = 0;
    std::vector<float> x;
    GenCommand c = {GC_TONE_SET, 0, 1, 0, 1000.0, 0.5};
    gen_commands_post(&q, &c);
    render_blocks(&q, &g, &n, 20, &x);  // 0.2 s
    check("peak after the ramp-in", peak(x, 4800, 9600), 0.5, 1e-3);
    check("zero crossings at 1 kHz in 0.1 s", crossings(x, 4800, 9600), 200, 2);
    c.freq_hz = 1500.0;  // phase-continuous retune
    gen_commands_post(&q, &c);
    render_blocks(&q, &g, &n, 20, &x);
    double bound = 2 * kPiD * 1500.0 * 0.5 / fs * 1.05;
    check("largest step across the retune, against 2 pi f A / fs", largest_step(x, 9000, 10600), 0, bound);
    check("zero crossings at 1.5 kHz in 0.1 s", crossings(x, 14400, 19200), 300, 2);
    c.amplitude = 0.25;  // cross-faded level change
    gen_commands_post(&q, &c);
    render_blocks(&q, &g, &n, 20, &x);
    check("largest step across the level change", largest_step(x, 18800, 20800), 0, bound);
    check("peak after the level change", peak(x, 24000, 28800), 0.25, 1e-3);
    check("generator sources during the cross-fade or after it", g.n_sources <= 2, 1, 0);
    GenCommand off = {GC_TONE_OFF, 0, 0, 0, 0.0, 0.0};
    gen_commands_post(&q, &off);
    render_blocks(&q, &g, &n, 20, &x);
    check("largest step across the switch-off", largest_step(x, 28400, 30000), 0, bound);
    check("silence after the ramp-out", peak(x, 33600, 38400), 0, 0);
    check("finished tone sources removed", static_cast<double>(g.n_sources), 0, 0);
    gen_free(&g);
}

int main() {
    std::printf("checks of the command path\n");
    check_layout();
    check_ring();
    check_abandoned();
    check_clients();
    check_tones();
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
