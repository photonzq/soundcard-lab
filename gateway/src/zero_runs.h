// Zero-run coding of the scope's persistence pictures on their way to the page (interfaces.md, Section 24.5). A
// picture is one byte per pixel and mostly zeros (in the live measurements 4 to 11 % of the bytes are lit, in long
// stretches), so the gateway sends it as tokens: the number of zero bytes, the number of literal bytes that follow,
// both as unsigned LEB128 (7 bits per byte, least significant first, the high bit set on every byte but the last),
// then the literal bytes. The tokens follow one another until the picture's bytes are filled; a literal may hold
// zeros, where a gap of zeros is too short to be worth a token of its own. Coding and decoding are one pass each,
// with no table and no state between pictures.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

// Append the coding of b[0 .. n) to out.
void zero_runs_append(std::string* out, const uint8_t* b, size_t n);

// Decode `len` coded bytes into out[0 .. n); false when the coding is cut short, runs past n or leaves bytes over.
bool zero_runs_decode(const uint8_t* src, size_t len, uint8_t* out, size_t n);
