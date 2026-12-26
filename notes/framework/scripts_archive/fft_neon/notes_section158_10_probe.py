r"""Plan Section 158.10: the user's decision on FFTW's NEON probe, which on AArch64 executes an A32 encoding as
`ands x16, x10, ...`: kept as upstream has it. Replaces the paragraph's last sentence, which left the choice to the
user, and wraps the paragraph again with notes_section158.py's wrapper. Idempotent. The file keeps its line endings.

Usage: python notes_section158_10_probe.py <repository root>"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_section158 import wrap  # noqa: E402

HEAD = "**One finding in FFTW's NEON code that the patch does not change.**"
OLD = ("It is nevertheless a latent fault, and the patch could make `have_simd_neon` return 1 on `__aarch64__` without "
       "the probe, one edit more, inert on other processors; that is left to the user.")
NEW = ("It is nevertheless a latent fault; the patch could make `have_simd_neon` return 1 on `__aarch64__` without the "
       "probe, one edit more, inert on other processors, but the user chose to keep the probe as upstream has it, so "
       "that the patched tree differs from FFTW's only by what the CMake build lacks and by FFTW's own later fix.")


def main():
    plan = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    start = text.find(HEAD)
    if start < 0:
        raise SystemExit("158.10's paragraph on the probe is not in the plan")
    end = text.find("\n\n", start)
    par = " ".join(text[start:end].split())
    if NEW in par:
        print("158.10's probe decision is in the plan already")
        return
    if OLD not in par:
        raise SystemExit("158.10's paragraph does not hold the sentence to replace")
    text = text[:start] + wrap(par.replace(OLD, NEW)) + text[end:]
    plan.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("158.10's probe decision written")


if __name__ == "__main__":
    main()
