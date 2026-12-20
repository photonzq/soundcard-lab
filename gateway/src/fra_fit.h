// The curve fit's messages on the FRA page (interfaces.md, Section 13.8; framework_plan.md, Section 111.14): the
// page's request with the measurement it shows and the fit's settings, the fit run on a task of its own with the
// gateway's lock released, a progress message after each fit of the climb, and the reply with the table, the climb, the
// residual and the fitted response at the request's frequencies. The fit itself is pz_fit.h's.
#pragma once

#include <complex>
#include <string>
#include <vector>

#include "pz_fit.h"
#include "yyjson.h"

struct Msg;

// A request as read: the measurement and the settings.
struct FraFitRequest {
    std::vector<double> f, snr_db;  // snr_db empty when the request has none
    std::vector<std::complex<double>> h;
    PzSettings settings;
    double id_num = 0.0;  // the request's id, echoed in its progress and reply: a number or a text
    std::string id_str;
    bool id_is_str = false;
};

// The `fit` action of the `fra` message: reads the request, answers an invalid one at once (fra_fit with its error),
// and starts the fit; a page's newer request stops its older one, whose reply then says "cancelled". With the lock
// held, as fra_handle runs.
void fra_fit_message(const Msg* m);
// The `fit_cancel` action: the fit the page asked for stops after the fit it is making, and replies "cancelled".
void fra_fit_cancel(const Msg* m);
// Whether a fit the page asked for has not replied yet (the REST front end's wait, interfaces.md, Section 39.2).
bool fra_fit_going(int page);

// ---- for the checks --------------------------------------------------------------------------------------------------
// The request's fields read from the message's root (an object); false with the reason for a field that is missing or
// of another kind or range.
bool fra_fit_parse(yyjson_val* root, FraFitRequest* out, std::string* error);
// The reply's text for the request and the fit's result (with the fitted response at the request's frequencies).
std::string fra_fit_reply_json(const FraFitRequest& rq, const PzResult& r);
std::string fra_fit_error_json(const FraFitRequest& rq, const std::string& error);
