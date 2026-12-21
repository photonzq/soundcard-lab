// The REST front end (notes/framework/framework_plan.md, Sections 50.4 and 50.9; interfaces.md, Section 39): programs
// control the instrument through one remote page, the server's page without a connection (server.h, remote_page), over
// three routes:
//
//   POST /api/v1/message[?wait=S]            a page message, handled as the remote page's; its replies and messages
//   GET  /api/v1/state[?field=PATH]          the state message, or one field of it
//   GET  /api/v1/traces/{name}[?after=N&wait=S]   the newest message the remote page keeps under a name
//
// Every answer carries Access-Control-Allow-Origin: *, and a preflight OPTIONS request is approved (by CivetWeb's own
// answer, remote.cpp), so that a page of another site (a plug-in) can use the routes: no guard, by the user's choice
// (Section 50.9). Everything runs in
// CivetWeb's threads; a route takes the gateway's lock as a page's message does, and never holds it while it waits.
#pragma once

#include "json.h"

// The routes (before server_start; gw_init calls it).
void remote_init();
// The state's field "remote": the program's last change (its address, the message's type, its time in seconds since
// 1970 and a count of the changes), or null before the first; every page's header shows it for 5 s.
void remote_state(yyjson_mut_doc* d, yyjson_mut_val* m);
// Whether a run that the page started is still going: the FRA's run or alignment, a curve fit, a sweep, an impedance
// sweep, a recording's start or an export, a preset's load, the STI levels' measurement, the zoom spectrum's single
// acquisition. The caller holds the gateway's lock.
bool remote_runs_going(int page);
