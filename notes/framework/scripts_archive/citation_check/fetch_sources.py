"""Fetch the open-source files that the DSP-core comments cite, into a fresh download folder.

Usage: python -I fetch_sources.py <download_dir>
Each file is saved under a flat name; a line per file reports the HTTP result and the size.
"""
import os
import sys
import urllib.request

FILES = {
    "pyroom_localization.py": "https://raw.githubusercontent.com/LCAV/pyroomacoustics/master/pyroomacoustics/experimental/localization.py",
    "pyroom_rt60.py": "https://raw.githubusercontent.com/LCAV/pyroomacoustics/master/pyroomacoustics/experimental/rt60.py",
    "pyfar_dsp.py": "https://raw.githubusercontent.com/pyfar/pyfar/main/pyfar/dsp/dsp.py",
    "pyrato_edc.py": "https://raw.githubusercontent.com/pyfar/pyrato/main/pyrato/edc.py",
    "qd_dd_inline.h": "https://raw.githubusercontent.com/BL-highprecision/QD/master/include/qd/dd_inline.h",
    "qd_inline.h": "https://raw.githubusercontent.com/BL-highprecision/QD/master/include/qd/inline.h",
    "gsl_svd.c": "https://raw.githubusercontent.com/ampl/gsl/master/linalg/svd.c",
    "lapack_dgesvj.f": "https://raw.githubusercontent.com/Reference-LAPACK/lapack/master/SRC/dgesvj.f",
    "lapack_dgsvj0.f": "https://raw.githubusercontent.com/Reference-LAPACK/lapack/master/SRC/dgsvj0.f",
    "lapack_dlahqr.f": "https://raw.githubusercontent.com/Reference-LAPACK/lapack/master/SRC/dlahqr.f",
    "scipy_matfuncs.py": "https://raw.githubusercontent.com/scipy/scipy/main/scipy/linalg/_matfuncs.py",
    "scipy_filter_design.py": "https://raw.githubusercontent.com/scipy/scipy/main/scipy/signal/_filter_design.py",
    "eispack_hqr.f": "https://www.netlib.org/eispack/hqr.f",
}


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, url in FILES.items():
        req = urllib.request.Request(url, headers={"User-Agent": "refcheck/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            with open(os.path.join(out, name), "wb") as f:
                f.write(data)
            print(f"ok   {name:28s} {len(data):8d} bytes  {url}")
        except Exception as e:  # report and go on
            print(f"FAIL {name:28s} {e}  {url}")


if __name__ == "__main__":
    main()
