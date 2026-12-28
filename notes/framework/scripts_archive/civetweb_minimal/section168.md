## 168. The gateway's CivetWeb without access to files: NO_FILES and NO_FILESYSTEMS, the gateway's own download sender, and MD5 out of the programs

The licences folder's README acknowledged two hash functions that CivetWeb compiles in, Steve Reid's SHA-1 and
L. Peter Deutsch's MD5, and said that both served the WebSocket handshake. The user asked why a server that uses no
cryptography needs them, and then asked that the parts of CivetWeb the gateway never uses (WebDAV, the authentication,
MD5) be left out of the programs. In the same step the user asked for a more readable sentence on the licence page.
This section records why each hash function is there, what CivetWeb's two build switches remove, what the gateway
supplies in exchange, the two texts that changed, and, in 168.6, what was checked before the user put off the builds
and what remains.

### 168.1 SHA-1 belongs to the WebSocket protocol, and MD5 to features that the gateway never used

The gateway builds CivetWeb with `NO_SSL` (`gateway/CMakeLists.txt`), so nothing is encrypted or signed: the pages
talk plain `http://` and `ws://`. SHA-1 enters through the WebSocket opening handshake. The browser sends a random
`Sec-WebSocket-Key`; the server appends the fixed GUID `258EAFA5-E914-47DA-95CA-C5AB0DC85B11`, takes the SHA-1 of the
result and returns it base64-encoded as `Sec-WebSocket-Accept` (RFC 6455, Section 4.2.2, step 5, item 4). A client
whose reply carries another value must fail the connection (RFC 6455, Section 4.1, the validation of the server's
response, step 4). The value shows that the server understood a WebSocket request (RFC 6455, Section 1.3); it keeps
nothing secret, since the key and the GUID are both public, so SHA-1's weakness to collisions does not matter here.
CivetWeb computes it in `send_websocket_handshake`, its only use of SHA-1, with its own `sha1.inl`, because `NO_SSL`
leaves no OpenSSL to take SHA-1 from.

MD5 has no part in the handshake. CivetWeb includes `md5.inl` unconditionally and uses it in three places: the
authentication by password files (`check_password_digest`, the Basic check in `read_auth_file`, and
`mg_modify_passwords_file`; such a file stores MD5 of "user:realm:password"), WebDAV's lock tokens (`dav_lock_file`),
and the TLS session context (`init_ssl_ctx_impl`, which `NO_SSL` already removed). The gateway sets no document root,
no password file and no authentication domain (`gateway/src/server.cpp`, the options it gives `mg_start`), so none of
this ever ran. The code stayed in the programs all the same, because `handle_request` calls `check_authorization` on
every request, and that function can reach `authorize`, `read_auth_file` and `mg_md5`.

### 168.2 What NO_FILES and NO_FILESYSTEMS remove

CivetWeb 1.16 has two switches for this. Its own comment, before the test that the two are consistent, says that
`NO_FILES` "only disables the automatic mapping between URLs and local file names", while `NO_FILESYSTEMS` removes
every access to files and requires `NO_FILES` as well. Table 393 gives the parts that matter, from the preprocessor
conditions around each function, which `scripts_archive/civetweb_minimal/civetweb_guards.py` reads out of
`civetweb.c`.

| Part of CivetWeb | Its functions | Before | With `NO_FILES` | With `NO_FILESYSTEMS` too |
|---|---|---|---|---|
| WebDAV and the writing of files | `handle_propfind`, `dav_lock_file`, `dav_unlock_file`, `dav_proppatch`, `dav_mkcol`, `put_file`, `delete_file`, `is_authorized_for_put` | in | out | out |
| The mapping of addresses to files under a document root, and OPTIONS | the file part of `interpret_uri` and `handle_request`, `send_options` | in | out | out |
| The authentication by password files | `open_auth_file`, `read_auth_file`, `authorize`, `mg_check_digest_access_authentication`; `check_authorization` becomes `return 1` | in | in | out |
| Directory listings, server-side includes, the static-file handler, log files | `handle_directory_request`, `handle_ssi_file_request`, `handle_static_file_request`, `mg_fopen` | in | in | out |
| The sending of a file | `mg_send_file`, `mg_send_mime_file`, `mg_send_mime_file2`, `mg_send_file_body` | in | in | out |
| MD5 and the writing of password files | `md5.inl`, `mg_md5`, `check_password_digest`, `mg_modify_passwords_file` | in | in, called | compiled, called by nothing |

*Table 393. The parts of CivetWeb 1.16 that the gateway's build keeps or removes, by the preprocessor conditions around
each function in `civetweb.c` (`scripts_archive/civetweb_minimal/civetweb_guards.py`). "Before" is the gateway's build
until now, `NO_SSL USE_WEBSOCKET NO_CGI NO_CACHING USE_IPV6`; the gateway now builds with both switches added.*

Neither switch changes what a page or a script receives. Every route of the gateway is a handler registered with
`mg_set_request_handler`. An address that no handler takes was answered 404 before, since there is no document root,
and is answered 404 now (`civetweb.c`, `handle_request`, step 9a under `NO_FILES`). The gateway answers the browsers'
OPTIONS requests for its remote interface itself (`gateway/src/remote.cpp`). `mg_start` now refuses a `document_root`
option, which the gateway never gives.

### 168.3 What the gateway supplies in exchange: a download sender, two log functions, and a link that drops unused code

The first is the downloads. CivetWeb's `mg_send_mime_file2` sent the data folder's files: a recording
(`gateway/src/record_web.cpp`, `download`), a snapshot's file and one of the user's files (`gateway/src/files.cpp`,
`files_download_route` and `data_file_route`). `http_send_download` in `gateway/src/server.cpp` takes its place. The
pages' own files already came from the gateway's `http_send_file`, which reads a file whole; a recording can be large,
so the new function streams it in pieces of 64 KiB. It keeps what a download uses of HTTP (RFC 9110):

- HEAD, Last-Modified (Section 8.8.2), an entity tag made as `http_etag_of` makes it (Section 8.8.3) and Date (Section
  6.6.1);
- one byte range, the user's choice, so that a browser can resume a broken download. "bytes=first-last",
  "bytes=first-" and "bytes=-length" (Section 14.1.1) are answered 206 with Content-Range (Sections 15.3.7 and 14.4).
  A range that cannot be satisfied, that is an int-range starting at or beyond the end or a suffix of length zero
  (Section 14.1.2), is answered 416 with "bytes */length" (Section 15.5.17). Anything else, such as several ranges,
  another unit, or an int-range whose last byte precedes its first, which Section 14.1.1 calls invalid, gets the whole
  file, as Section 14.2 allows a server to do. A range is honoured for GET alone (Section 14.2);
- If-Range (Section 13.1.5), which lets a range through only with an entity tag equal to the file's by the strong
  comparison. A date there counts as a mismatch and sends the whole file, because a modification time to the second
  is weak unless it can be shown to be strong (Section 8.8.2.2), and a browser resumes with the entity tag that every
  download carries.

On Windows the file is opened by its wide name, as CivetWeb's `mg_fopen` did, so that a name in any script works.
Four things differ from CivetWeb's sender. CivetWeb sent `name.gz` with Content-Encoding gzip in place of `name` when
such a file lay beside it and the browser accepted gzip; the new sender always sends the file that was named.
CivetWeb ignored If-Range and could resume a file that had changed in between; the new sender checks it. CivetWeb did
not test a range's first byte against the file's length; the new sender answers 416. The new sender also adds Date.
Neither answers these downloads with 304: `NO_CACHING` had already kept CivetWeb from it, and the routes send
`Cache-Control: no-store`.

The second is CivetWeb's two log functions. Without a file system, `civetweb.c` stops the build unless its error
function and its access-log function come from outside ("Must either enable filesystems or provide a custom
mg_cry_internal_impl implementation", and the same for `log_access`). With `MG_EXTERNAL_FUNCTION_mg_cry_internal_impl`
and `MG_EXTERNAL_FUNCTION_log_access` defined, it includes `external_mg_cry_internal_impl.inl` and
`external_log_access.inl` by name. `gateway/civetweb_local/` holds both: each is CivetWeb 1.16's own function (MIT
licence) without its file part, and the access log also without its Lua part. An error message still reaches the
gateway's `log_message` callback, which reports why the server could not listen (`gateway/src/server.cpp`,
`start_message`), and an access line would still reach a `log_access` callback, which the gateway does not set. These
are files beside CivetWeb, not changes to `civetweb.c`, whose two local changes stay as `gateway/README.md` lists them.

The third is the link. With `NO_FILESYSTEMS`, `check_password_digest` loses its only caller and the compiler drops it,
but `mg_md5` and `mg_modify_passwords_file` are public functions and stay in CivetWeb's object file. MSVC's `/O2`
already puts each function in its own section (`/Gy`), and the release link drops the sections that nothing calls
(`/OPT:REF`, which the top `CMakeLists.txt` also gives with the debug files). GCC and Clang do the same only with
`-ffunction-sections -fdata-sections` at compilation and `--gc-sections` at the link, which the Linux build did not
have. `gateway/CMakeLists.txt` now compiles CivetWeb with the first two and gives `--gc-sections` to every program and
library that links CivetWeb, as a link option that the civetweb target passes on: the gateway, the recorder, their
Android libraries and the check programs.

### 168.4 The licence page and the licences README

The user asked that the licence page's sentence "The program and the components it contains, each under its own
licence; README.txt says which is which." be rewritten in a more readable form. `packaging/web_licenses.cmake` now
writes "Below are the licences of this program and of the parts it includes. README.txt explains which licence covers
which part." The licences README no longer names MD5, which the programs should no longer contain (168.6), and says
what SHA-1 is for: "CivetWeb compiles in Steve Reid's SHA-1, which is in the public domain, for the WebSocket
handshake." The source tree still holds `md5.inl` with its notice intact, which is what its zlib-style licence asks of
a source distribution.

### 168.5 The checks added to files_check

`files_check` now sends requests with extra headers and keeps a reply's headers. It downloads a file of 16 bytes whose
name is not ASCII (a u with diaeresis and a sharp s, in UTF-8) and checks:

- the whole file, with Accept-Ranges, Content-Length, an entity tag, Last-Modified and Date;
- the ranges "bytes=2-5", "bytes=10-", "bytes=-3", "bytes=12-100" and "BYTES=0-0", answered 206 with their
  Content-Range;
- "bytes=16-" and "bytes=-0", answered 416 with "bytes */16";
- "bytes=5-2", two ranges and another unit, answered 200 with the whole file;
- If-Range with the file's entity tag (206), with another tag and with a date (200, the whole file);
- HEAD with and without a range (200, no body, no Content-Range).

### 168.6 What the builds and the scans of the programs show

The first Windows build of the change, before the user put off the builds, ran the check programs in alphabetical order
up to `main_check` before it was stopped. Two of `files_check`'s new checks failed, "Range with If-Range of another tag"
and "Range with If-Range of a date": they received the file from its third byte under a Content-Length of 16. The
sender set the range aside when If-Range turned it down, but still sought to the range's first byte. It now seeks to
the start unless it sends a range, and 0ce5a954 holds that fix.

On the user's word the change was then built again at 0ce5a954, on Windows and on the Linux test computer:

- Windows (msvc-release, `scripts_archive/civetweb_minimal/build_gateway_checks.ps1`): no compiler warning, and 42 of
  the 45 gateway check programs pass, `files_check` with all 526 of its checks. The other three, `engine_link_check`,
  `rec_trigger_check` and `recorder_check`, stopped at their first step, which creates a stand-in engine and needs the
  engine's shared-memory name to be free; Windows answered error 183 (the name exists) because the program's package
  was running on this computer. The same three pass on Linux.
- Linux (`build.sh --run-checks` in an export of 0ce5a954, `scripts_archive/civetweb_minimal/linux_android_run.sh`):
  no compiler warning, and all 45 gateway check programs and all 33 page checks pass. Of the engine's 11 diagnostics,
  `dsp_checks` fails one check of 1097: the filter figures' settling time to 99 % came out 0.502255876 s against the
  reference 0.502256035 s, an error of $1.6\times10^{-7}$ s against a tolerance of $10^{-9}$ s. The engine is no part
  of this change, so this is a separate finding.
- The Linux package (`packaging/build_package_linux.sh`) built with no warning, and `packaging/package_check_linux.py`
  passes all its checks. Nothing was installed.
- Android (`build_android.sh --checks`) stopped first because the static HDF5 for Android lies under the Android work's
  own home folder, not under the real one. The rerun, with a home folder that links to those libraries
  (`scripts_archive/civetweb_minimal/android_rerun.sh`), was paused on the user's word at the gateway's 37th of 89 build
  steps, and has not finished.

The scans (`scripts_archive/civetweb_minimal/binary_scan.py`, and on Linux the symbol names that `nm` lists) show that
CivetWeb's MD5 has left the programs:

- The Windows gateway shrank from 9 333 760 to 9 292 288 bytes, by 41 472 bytes (0.44 %). Each of MD5's constants
  $T_1$, $T_2$ and $T_3$ occurs once in it instead of twice, and `.htpasswd` and CivetWeb's message on ranges of
  gzipped files no longer occur. SHA-1's round constants (20 times each) and `Sec-WebSocket-Accept` remain. The
  recorder, which never contained CivetWeb's server, holds no MD5 before or after.
- The copy left is FFTW's. FFTW 3.3.10 has an MD5 of its own (`kernel/md5.c`, GPL-2.0-or-later, by Matteo Frigo and
  MIT), with which its planner hashes problems (`kernel/planner.c`, `kernel/problem.c`). `fftw3.lib` holds $T_1$ once,
  and so do `engine.exe` and `fft_wisdom.exe`, which link FFTW and not CivetWeb. FFTW's licence text in the package
  covers it, so the licences README needs no line on MD5.
- On Linux the gateway, both as built and as packaged, holds FFTW's `fftw_md5*` functions and CivetWeb's `SHA1_*`
  functions, but none of `mg_md5`, `md5_append`, `md5_process` and `mg_modify_passwords_file`, which CivetWeb's object
  file still defines: `--gc-sections` removed them. Its recorder holds no MD5.

Three things remain: the Android build, paused, which resumes where it stopped when its process group is continued
(SIGCONT) or can be started afresh; the three Windows checks that need no engine to be running; and the runnable
Windows package, which was running and so was not refreshed.
