// The pages' files compressed by gzip for a browser that accepts it (interfaces.md, Section 8.11; framework_plan.md,
// Section 43.3, item 2): text, scripts, style sheets, JSON and SVG, compressed by zlib-ng (the library the gateway
// links for the persistence pictures, picture_deflate.h) at level 6, once per file and version, kept in memory and sent
// with "Content-Encoding: gzip", which the browser undoes. A gateway built without zlib-ng (GATEWAY_ZLIBNG off, as a
// developer's build is by default) sends every file as it is. http_file_reply (server.cpp) uses these.
#pragma once

#include <string>

// Whether this gateway compresses the pages' files (built with zlib-ng).
bool page_gzip_available();

// Whether a request's Accept-Encoding (RFC 9110, Section 12.5.3) takes gzip: a coding "gzip" or "x-gzip", or else "*",
// whose weight (";q=") is above 0; "gzip;q=0" refuses gzip even beside "*". Absent: no.
bool page_gzip_accepted(const char* accept_encoding);

// Whether a file of this media type (as mime_type gives it) is worth compressing: text/*, JavaScript, JSON and SVG.
// Fonts (WOFF2), pictures, sound and archives are compressed already and go as they are.
bool page_gzip_type(const char* content_type);

// The entity tag of a file's gzip form: the file's own tag with "-gz" before its closing quote, since the two forms
// differ byte for byte and a strong tag names one form (RFC 9110, Section 8.8.3).
std::string page_gzip_tag(const std::string& etag);

// The gzip form kept for the file at `path` whose version (entity tag, http_etag_of) is `etag`: true when one is kept
// for that version, with *use (whether the gzip form is shorter than the file, and so sent) and, if so, *gz; false when
// none is kept for it.
bool page_gzip_lookup(const std::string& path, const std::string& etag, std::string* gz, bool* use);

// Compress `body`, the file at `path` of version `etag`, and keep the result for that version, a newer version taking
// its place: true with *gz when the gzip form is shorter than the file; false otherwise, which is kept too so that the
// file is not tried again, and without zlib-ng.
bool page_gzip_store(const std::string& path, const std::string& etag, const std::string& body, std::string* gz);

// How many files have been compressed so far: for the checks (a file served again is not compressed again).
unsigned long page_gzip_made();

// Undo gzip, for the checks (the browser does it for the pages): false without zlib-ng and for damaged data.
bool page_gunzip(const std::string& gz, std::string* out);
