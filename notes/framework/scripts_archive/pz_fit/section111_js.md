### 111.13 JavaScript offers the eigenvalues and the singular value decomposition, but no sound least-squares solver for a plain page

Before choosing where the fit runs (D1), the user asked whether ready-made linear-algebra routines exist in JavaScript.
A fit in the page needs the eigenvalues of a general real matrix of up to about 45 rows (Eq. 453), the singular value
decomposition of a tall real matrix of up to about 5000 rows and 45 columns (the solution of Eq. 452), a nonlinear
least-squares solver for about 45 parameters and 5000 residuals (Eq. 454), and complex arithmetic. The pages load plain
scripts, without a bundler or modules (`frontend/web/fra.html`), and the project is under the MIT licence, so a library
must ship a file a script tag can load, under a licence that allows it in the project. The libraries' documentation,
source files and issue trackers were read on the web on 20 December 2026; nothing was installed or run. The page
already holds each point's SNR with each measurement (`snrValues` in `frontend/web/fra.js`), so the weights need nothing
from the gateway.

**ml-matrix covers the eigenvalues and the singular value decomposition.** It is MIT-licensed and maintained (version
6.15.1, October 2026), and its browser file `matrix.umd.js` (70 407 bytes, about 17 kB compressed) defines a global
`mlMatrix` [JS1]. Its `EigenvalueDecomposition` is JAMA's port of EISPACK's reduction to Hessenberg form and Francis
double-shift QR (`orthes`, `hqr2`), returning the real and imaginary parts of the eigenvalues, with no balancing step
and no limit on the iterations [JS1, `src/dc/evd.js`]; its own tests of a nonsymmetric matrix are a 3 × 3 and a 2 × 2.
Its `SingularValueDecomposition` is LINPACK's Golub–Kahan routine as JAMA ported it, which serves a tall matrix and
computes the right singular vectors alone on request [JS1, `src/dc/svd.js`].

**No plain-script package offers a sound least-squares solver.** The only Levenberg–Marquardt that loads from a script
tag is version 4 of `ml-levenberg-marquardt` inside the maintainers' "ML" bundle (274 kB); it forms and inverts the
normal equations, which squares the condition number, keeps no rejected step, stops only on an absolute sum of
squares, and differentiates with a fixed step of 0.1; version 5 improves some of this but ships only as an ES module
[JS2]. Other packages offer quasi-Newton or simplex minimisers without the least-squares structure, or are under the GPL.

**Pyodide brings NumPy and SciPy into the page.** It loads from a script tag and gives LAPACK's eigenvalues and singular
value decomposition and SciPy's `least_squares`, so the fit of `pz_fit_candidates.py` would run nearly as written, at the
cost of about 29 MB loaded at first use, a start of some seconds, and files to serve from the gateway if the program is
to work without the internet [JS3].

**The others fall short.** mathjs computes the eigenvalues of a general matrix since version 9.4 (2021), but by explicitly
shifted QR with a full dense QR at every sweep, which its documentation calls not high-precision, and it has no singular
value decomposition [JS4]. numeric.js has both, but its last release was in 2012 and its singular value decomposition has
open bugs [JS5]. stdlib's LAPACK has no driver routine yet, neither `dgeev` nor `dgesvd` [JS7]. Eigen compiled to
WebAssembly (1 MB) needs a shim to load from a script tag and its memory freed by hand [JS8]. A JavaScript translation of
reference LAPACK, with `dgeev` (with balancing) and `dgesvd`, appeared in December 2026, ships ES modules only and is
labelled experimental by its author [JS6].

Table 283 sets out what each place for the fit takes from a library and what it must write. In every place the fit's own
logic is written once: the bases of Eq. 452 (complex arithmetic in pairs of arrays), the climb, the reduction, the
cancellation, the forms of Eqs. 461 to 463 and the synthesis. A fit in the page also has to run in a Web Worker, which
loads `matrix.umd.js` with `importScripts`, so that a climb of a few seconds does not stall the page and a decomposition
that does not converge can be stopped; and EISPACK's balancing (`balanc`, about 40 lines) is worth adding before the
eigenvalues, which ml-matrix leaves out.

*Table 283. What each place for the fit takes from a library and what it must write; the fit's own logic (bases,
climb, reduction, cancellation, forms, synthesis) is written in all three.*

| Place | From a library | Written for the fit | Other costs |
|---|---|---|---|
| (a) The gateway, C++ | The project's own least squares (`lsq_trf`), singular value decomposition (`lsq_svd`) and roots (`poly_roots`) | The eigenvalues of a general matrix (a port of EISPACK's `hqr` or LAPACK's `dhseqr`, a few hundred lines); the message each way | One fit for the page, the REST interface and the Python library; a message each way |
| (b) The page, with ml-matrix | Eigenvalues and singular value decomposition, ml-matrix (MIT, about 17 kB compressed) [JS1] | The least squares (a port of the gateway's `lsq_trf` to JavaScript, or a Levenberg–Marquardt on ml-matrix's decomposition); balancing; the Web Worker | The first third-party script the pages load, kept with its licence as the fonts are; the fit only in the page |
| (c) The page, with Pyodide | NumPy and SciPy, everything numerical [JS3] | The exchange of arrays between the page and Python; the fit of `pz_fit_candidates.py` adapted | About 29 MB loaded at first use and served by the gateway for offline use; a start of some seconds |
