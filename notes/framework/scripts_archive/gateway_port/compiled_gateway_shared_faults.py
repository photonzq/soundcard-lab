"""The three faults the compiled gateway had ported as is from the Python gateway (framework_plan.md, Section 36.7),
fixed as in python_gateway_faults.py:

2. The input filter's result number (g_seen) goes back to 0 when the results mapping closes (filter_results_closed,
   called from close_results beside the other parts' hooks).
3. A channel whose only filter is the Gaussian FIR beside an equaliser on another channel is no longer switched off.
4. The generator filter's pole-zero list: a block's roots at z = 0 cancel in pairs, and a root left at the origin is
   left out of the natural frequencies (it has no image in the s-plane).

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{rel}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("gateway/src/modules.h", [
    ("""void filter_engine_setup();""",
     """void filter_engine_setup();
void filter_results_closed();  // a new mapping counts its results from 0"""),
])

patch("gateway/src/gw_core.cpp", [
    ("""    main_results_closed();
    fra_results_closed();
    sweep_stop("engine");""",
     """    main_results_closed();
    fra_results_closed();
    filter_results_closed();
    sweep_stop("engine");"""),
])

patch("gateway/src/input_filter.cpp", [
    ("""bool filter_has_name() { return !g_name.empty(); }""",
     """bool filter_has_name() { return !g_name.empty(); }

// The results mapping closed: a new engine's mapping counts its results from 0, so its filter slot is read from its
// first result rather than once its count passes the old engine's.
void filter_results_closed() { g_seen = 0; }"""),
    ("""    if (rows.empty()) {
        const CmdResult r = gw_cmd(CMD_FILTER_OFF, 0, {}, {0, 0, int64_t(1) << c, 0});""",
     """    if (rows.empty() && !(d && d->sigma > 0.0)) {  // a Gaussian FIR alone has no sections but is a filter
        const CmdResult r = gw_cmd(CMD_FILTER_OFF, 0, {}, {0, 0, int64_t(1) << c, 0});"""),
])

patch("gateway/src/genfilter_design.cpp", [
    ("""// The roots with Im >= 0 (each conjugate pair once) as {f, q, real, n}, equal ones counted together.
static std::vector<GfRootGroup> group(const std::vector<GfComplex>& items, double fs) {
    std::vector<GfRootGroup> out;
    for (const GfComplex& r : items) {
        if (r.imag() < -1e-12 * std::max(std::abs(r), 1e-300)) continue;""",
     """static const double kOrigin = 1e-12;  // |z| at or below which a root counts as z = 0 (genfilter.ORIGIN)

// The roots with Im >= 0 (each conjugate pair once) as {f, q, real, n}, equal ones counted together; a root at z = 0
// has no image in the s-plane and is left out.
static std::vector<GfRootGroup> group(const std::vector<GfComplex>& items, double fs) {
    std::vector<GfRootGroup> out;
    for (const GfComplex& r : items) {
        if (r.imag() < -1e-12 * std::max(std::abs(r), 1e-300) || std::abs(r) <= kOrigin) continue;"""),
    ("""    for (const GfRow& row : d.par) {
        std::vector<GfComplex> zr, pr;
        section_roots(row, &zr, &pr);
        take(d.par_block, {}, pr);
    }
    std::vector<size_t> idx(order.size());""",
     """    for (const GfRow& row : d.par) {
        std::vector<GfComplex> zr, pr;
        section_roots(row, &zr, &pr);
        take(d.par_block, {}, pr);
    }
    // SciPy pairs an odd-order filter's roots so that one section has two zeros and one pole and another one zero and
    // two poles; each then carries a root at z = 0 that the other cancels. A block's roots at the origin cancel in
    // pairs, in its own lists and in the z-plane lists (the last ones of the block first, as genfilter.roots does).
    for (size_t e = 0; e < order.size(); ++e) {
        auto at_origin = [](const GfComplex& r) { return std::abs(r) <= kOrigin; };
        const long nz = std::count_if(pz[e].begin(), pz[e].end(), at_origin);
        const long np = std::count_if(pp[e].begin(), pp[e].end(), at_origin);
        const long k = std::min(nz, np);
        if (k == 0) continue;
        for (std::vector<GfComplex>* list : {&pz[e], &pp[e]}) {
            long left = k;
            std::vector<GfComplex> kept;
            for (const GfComplex& r : *list) {
                if (left > 0 && at_origin(r)) --left;
                else kept.push_back(r);
            }
            *list = kept;
        }
        for (std::vector<std::array<double, 3>>* flat : {&out->zeros, &out->poles}) {
            long left = k;
            for (size_t i = flat->size(); i-- > 0 && left > 0;) {
                const auto& v = (*flat)[i];
                if (static_cast<int>(v[2]) == order[e] && std::hypot(v[0], v[1]) <= kOrigin) {
                    flat->erase(flat->begin() + static_cast<long>(i));
                    --left;
                }
            }
        }
    }
    std::vector<size_t> idx(order.size());"""),
])
