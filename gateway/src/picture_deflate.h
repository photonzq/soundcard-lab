// Deflate for the persistence pictures after their zero-run coding (interfaces.md, Section 24.5; framework_plan.md,
// Section 73): zlib-ng 2.2.4 at level 1, in the zlib format (RFC 1950), which a page inflates with
// DecompressionStream("deflate"). A gateway built without zlib-ng (GATEWAY_ZLIBNG off) sends the zero-run coding alone;
// these functions then do nothing and say so.
//
// On the 48 pictures of performance_review.md ("The FFT engines and zlib on the Linux computer"), level 1 after the
// zero-run coding shrank a default picture from 45.9 kB to 22.6 kB in 0.21 ms more on the Linux computer.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

// Whether this gateway deflates (built with zlib-ng).
bool picture_deflate_available();

// zlib-ng's version, "2.2.4", or "" without it.
const char* picture_deflate_version();

// Deflate b[0 .. n) into *out (replaced) at level 1. False, with *out empty, without zlib-ng, when deflating fails, or
// when the result is not shorter than n, in which case the bytes go as they are. One stream is kept and reset for
// each picture; calls from several threads take turns.
bool picture_deflate(const uint8_t* b, size_t n, std::string* out);

// Inflate src[0 .. len) into exactly out[0 .. n): false without zlib-ng, or when the data are damaged, end short or
// hold more than n bytes. For the checks; the pages inflate in the browser.
bool picture_inflate(const uint8_t* src, size_t len, uint8_t* out, size_t n);
