"""Figure: C++, C# and Rust for the native engine, against the properties that the engine needs.

Marks follow Section 13.12 of the note and its sources:
  No garbage-collector pauses      C# runs on a collector that "can briefly pause the application" even in its low-latency
                                   modes (Microsoft, latency modes); C++ and Rust have no collector.
  Memory-safe by default           C# and safe Rust check memory access; C++ does not.
  Concurrency errors at compile    the Rust book: "many concurrency errors are compile-time errors in Rust".
  WASAPI exclusive with gap flags  C++ calls the API directly; NAudio (C#) and the wasapi crate (Rust) cover exclusive mode.
  ALSA hw device                   alsa-lib (C), the alsa crate (Rust); NAudio's ALSA package (partial, Section 10).
  ASIO                             the SDK is C++; NAudio has its own binding; Rust through an optional build feature
                                   with the SDK (CamillaDSP's asio-backend, cpal's asio-sys), so partial.
  Permissive FFT                   pocketfft (C++), FftSharp and Math.NET (C#), RustFFT (Rust).
  Open engine of this kind         Open Sound Meter (C++), CamillaDSP (Rust); none found in C#.
  One build tool                   cargo (Rust) and the dotnet command (C#) build on Windows and Linux; C++ builds with
                                   CMake but fetches its libraries per platform (partial).

Writes figures/engine_language_matrix.png (600 dpi) and .pdf.  Run:  python fig_engine_language_matrix.py
"""

from pathlib import Path

from fig_program_matrix import draw_matrix

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "engine_language_matrix"

GROUPS = [
    ("Real-time engine", ["No collector pauses", "Memory-safe by default", "Concurrency errors at compile time"]),
    ("Audio access", ["WASAPI exclusive", "ALSA hw device", "ASIO"]),
    ("Parts and practice", ["Permissive FFT", "Open engine of this kind", "One build tool"]),
]

ROWS = [
    ("C++", "Y N N  Y Y Y  Y Y P"),
    ("C# (.NET)", "N Y N  Y P Y  Y N Y"),
    ("Rust", "Y Y Y  Y Y P  Y Y Y"),
]

if __name__ == "__main__":
    draw_matrix(GROUPS, ROWS, OUT, figsize=(5.6, 2.6), partial_label="Partly or with conditions")
