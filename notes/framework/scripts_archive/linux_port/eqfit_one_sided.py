"""The equaliser fit check (gateway/checks/eqfit_check.cpp, section 3) fails a fit only when its cost is above
Python's spread, no more when it is below: on Linux the first fit of case 2 (96 kHz, taper) reached a cost of 4.94
against Python's 18.34, a deeper minimum of the same ill-conditioned problem. Before that it now checks that the
residual is Python's own function (at Python's x it gives Python's cost), so that a lower cost cannot come from a
different function, and the information line gives both solutions as the two shelves' frequency, gain and Q.
Each edit is an exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/linux_port/eqfit_one_sided.py
"""
import sys

PATH = "gateway/checks/eqfit_check.cpp"
EDITS = [
    ("            check_num(tag + \" cost, within Python's spread\", res.cost, cost_ref,\n"
     "                      std::max(1e-9 * cost_ref, kSpreadFactor * cost_spread));\n",
     "            // The residual is Python's own function: at Python's x it gives Python's cost. A cost found here below\n"
     "            // Python's by more than its spread is then a deeper minimum of the same function, not an error: the\n"
     "            // solver's path parts from Python's where the shelves' frequency and Q have a gradient of rounding noise\n"
     "            // alone (a shelf near 0 dB is flat whatever its frequency and Q), and it may end in another basin, as on\n"
     "            // Linux, whose C library rounds sin, cos, pow and log10 otherwise. Only a cost above the spread fails.\n"
     "            const std::vector<double> x_ref = arr_num(yyjson_obj_get(jc, \"x\"));\n"
     "            std::vector<double> r_ref;\n"
     "            shelf_residual(x_ref, &r_ref, &sp);\n"
     "            double cost_at_ref = 0.0;\n"
     "            for (double v : r_ref) cost_at_ref += 0.5 * v * v;\n"
     "            check_num(tag + \" cost at Python's x, the same function\", cost_at_ref, cost_ref,\n"
     "                      1e-9 * std::max(1.0, cost_ref));\n"
     "            const double cost_tol = std::max(1e-9 * cost_ref, kSpreadFactor * cost_spread);\n"
     "            const bool deeper = res.cost < cost_ref - cost_tol;\n"
     "            char cvb[32], crb[32];\n"
     "            std::snprintf(cvb, sizeof(cvb), \"%.12g\", res.cost);\n"
     "            std::snprintf(crb, sizeof(crb), \"%.12g\", cost_ref);\n"
     "            report(res.cost <= cost_ref + cost_tol,\n"
     "                   tag + (deeper ? \" cost, below Python's: a deeper minimum\" : \" cost, not above Python's spread\"),\n"
     "                   cvb, crb, std::max(0.0, res.cost - cost_ref), cost_tol);\n"),
    ("            std::printf(\"info %s: nfev %d, Python %d (perturbed runs %s); status %d, Python %d; x %s Python's \"\n"
     "                        \"(max relative difference %.2e, its perturbed runs up to %.2e)\\n\",\n"
     "                        tag.c_str(), res.nfev, nfev_ref, nfev_runs.c_str(), res.status,\n"
     "                        static_cast<int>(num(jc, \"status\")), x_diff <= kExactRel ? \"as\" : \"apart from\", x_diff,\n"
     "                        x_spread);\n",
     "            std::printf(\"info %s: nfev %d, Python %d (perturbed runs %s); status %d, Python %d; x %s Python's \"\n"
     "                        \"(max relative difference %.2e, its perturbed runs up to %.2e)\\n\",\n"
     "                        tag.c_str(), res.nfev, nfev_ref, nfev_runs.c_str(), res.status,\n"
     "                        static_cast<int>(num(jc, \"status\")), x_diff <= kExactRel ? \"as\" : \"apart from\", x_diff,\n"
     "                        x_spread);\n"
     "            // the two solutions as shelves: x holds log10 of the frequency, the gain in dB and log10 of Q per shelf\n"
     "            const auto shelves = [](const std::vector<double>& x) {\n"
     "                char b[160];\n"
     "                std::snprintf(b, sizeof(b), \"low shelf %.1f Hz %+.2f dB Q %.2f, high shelf %.1f Hz %+.2f dB Q %.2f\",\n"
     "                              std::pow(10.0, x[0]), x[1], std::pow(10.0, x[2]), std::pow(10.0, x[3]), x[4],\n"
     "                              std::pow(10.0, x[5]));\n"
     "                return std::string(b);\n"
     "            };\n"
     "            std::printf(\"info %s: here %s, cost %.6g; Python %s, cost %.6g\\n\", tag.c_str(), shelves(res.x).c_str(),\n"
     "                        res.cost, shelves(x_ref).c_str(), cost_ref);\n"),
]


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    eol = "\r\n" if "\r\n" in t else "\n"
    for old, new in EDITS:
        old, new = old.replace("\n", eol), new.replace("\n", eol)
        if t.count(old) != 1:
            sys.exit(f"{t.count(old)} matches of {old[:70]!r}; nothing written")
        t = t.replace(old, new)
    open(PATH, "w", encoding="utf-8", newline="").write(t)
    print(f"{PATH}: {len(EDITS)} edits")


if __name__ == "__main__":
    main()
