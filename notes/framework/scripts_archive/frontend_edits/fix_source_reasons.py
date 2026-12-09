"""The generator's source refusals name the setting (within the 31 characters of the reply field), the console detail of
a refused source gives what was requested, and the scope's warning about a silent trigger tone fits the field.
Argument: the repository root."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("engine/src/gen_commands.cpp", [
    ('''    *info = 0.0;
    *why = "settings out of range";
    int n = -1;
    switch (r->kind) {
    case SRK_WHITE_NOISE:
        if (!(r->amplitude >= 0.0)) return false;
        n = gen_add_noise(st, mask, r->amplitude, r->seed, r->sub == 1, 0, UINT64_MAX, ramp);
        break;
    case SRK_PINK_NOISE:
        if (!(r->amplitude >= 0.0)) return false;
        n = gen_add_pink(st, mask, r->amplitude, r->seed, 0, UINT64_MAX, ramp);
        break;
    case SRK_WAVE:
        if (!(r->freq > 0.0 && r->freq < nyq) || r->sub > WAVE_SAWTOOTH || !(r->amplitude >= 0.0)) return false;''',
     '''    *info = 0.0;
    *why = "settings out of range";
// a refusal names the setting at fault, in at most 31 characters (the reply field of a command record)
#define REFUSE(text)  \\
    do {              \\
        *why = text;  \\
        return false; \\
    } while (0)
    const bool level_ok = r->amplitude >= 0.0;
    int n = -1;
    switch (r->kind) {
    case SRK_WHITE_NOISE:
        if (!level_ok) REFUSE("level must be 0 or more");
        n = gen_add_noise(st, mask, r->amplitude, r->seed, r->sub == 1, 0, UINT64_MAX, ramp);
        break;
    case SRK_PINK_NOISE:
        if (!level_ok) REFUSE("level must be 0 or more");
        n = gen_add_pink(st, mask, r->amplitude, r->seed, 0, UINT64_MAX, ramp);
        break;
    case SRK_WAVE:
        if (!(r->freq > 0.0 && r->freq < nyq)) REFUSE("frequency not in 0 to fs/2");
        if (r->sub > WAVE_SAWTOOTH) REFUSE("wave shape out of range");
        if (!level_ok) REFUSE("level must be 0 or more");'''),
    ('''    case SRK_DC:
        if (!std::isfinite(r->amplitude)) return false;''',
     '''    case SRK_DC:
        if (!std::isfinite(r->amplitude)) REFUSE("DC value is not a number");'''),
    ('''        if (!(r->freq > 0.0 && r->freq <= nyq && r->freq2 > 0.0 && r->freq2 <= nyq && r->length_s > 0.0) ||
            !(r->amplitude >= 0.0) || r->sub > SWEEP_LINEAR)
            return false;''',
     '''        if (!(r->freq > 0.0 && r->freq <= nyq && r->freq2 > 0.0 && r->freq2 <= nyq)) REFUSE("sweep Hz not in 0 to fs/2");
        if (!(r->length_s > 0.0)) REFUSE("sweep length must be above 0");
        if (r->sub > SWEEP_LINEAR) REFUSE("sweep kind out of range");
        if (!level_ok) REFUSE("level must be 0 or more");'''),
    ('''        if (r->period < 16 || (r->period & (r->period - 1)) != 0 || !(r->freq >= 0.0 && r->freq2 > r->freq) ||
            !(r->freq2 <= nyq) || !(r->amplitude >= 0.0))
            return false;''',
     '''        if (r->period < 16 || (r->period & (r->period - 1)) != 0) REFUSE("period: power of 2, 16 or more");
        if (!(r->freq >= 0.0 && r->freq2 > r->freq)) REFUSE("band low must be below high");
        if (!(r->freq2 <= nyq)) REFUSE("band not in 0 to fs/2");
        if (!level_ok) REFUSE("level must be 0 or more");'''),
    ('''        if (r->period < 16 || (r->period & (r->period - 1)) != 0 || r->n_tones < 1 || r->n_tones > 4 ||
            r->sub > PHASES_ZERO)
            return false;
        for (uint32_t i = 0; i < r->n_tones; ++i)
            if (!(r->tone_freq[i] > 0.0 && r->tone_freq[i] < nyq) || !(r->tone_amp[i] >= 0.0)) return false;''',
     '''        if (r->period < 16 || (r->period & (r->period - 1)) != 0) REFUSE("period: power of 2, 16 or more");
        if (r->n_tones < 1 || r->n_tones > 4) REFUSE("1 to 4 tones");
        if (r->sub > PHASES_ZERO) REFUSE("phases out of range");
        for (uint32_t i = 0; i < r->n_tones; ++i) {
            if (!(r->tone_freq[i] > 0.0 && r->tone_freq[i] < nyq)) REFUSE("tone Hz not in 0 to fs/2");
            if (!(r->tone_amp[i] >= 0.0)) REFUSE("tone level must be 0 or more");
        }'''),
    ('''        if (r->order < 2 || r->order > 20 || !(r->amplitude >= 0.0)) return false;''',
     '''        if (r->order < 2 || r->order > 20) REFUSE("order must be 2 to 20");
        if (!level_ok) REFUSE("level must be 0 or more");'''),
    ('''    if (n < 0) return false;
    *out = st->src[n];''',
     '''    if (n < 0) REFUSE("no room for another source");
#undef REFUSE
    *out = st->src[n];'''),
])

patch("engine/apps/engine_main.cpp", [
    ('''                    fail(r, &status, 3, why);''',
     '''                    DETAIL("requested: source %u kind %u (sub %u), frequency %g Hz, second %g Hz, level %g, length %g s, "
                           "period %u, order %u, tones %u; half the sample rate is %g Hz", r->target, q.kind, q.sub,
                           q.freq, q.freq2, q.amplitude, q.length_s, q.period, q.order, q.n_tones, 0.5 * rs.rate);
                    fail(r, &status, 3, why);'''),
    ('''                        text = "scope set; the trigger's tone does not play";''',
     '''                        text = "scope set; trigger tone silent";'''),
])
