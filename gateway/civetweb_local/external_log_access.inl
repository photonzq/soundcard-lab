/* CivetWeb's access log for the gateway, whose CivetWeb is built with NO_FILESYSTEMS and so has no access log file
 * (gateway/CMakeLists.txt; notes/framework/framework_plan.md, Section 168). civetweb.c includes this file in place of
 * its own log_access when MG_EXTERNAL_FUNCTION_log_access is defined, and without either it stops the build ("Either
 * enable filesystems or provide a custom log_access implementation"). This is CivetWeb 1.16's own log_access (MIT
 * licence, third_party/civetweb/LICENSE.md) with its file part and its Lua part left out: the line is made as there and
 * handed to the server's log_access callback. The gateway sets no such callback (gateway/src/server.cpp sets only
 * log_message), so that today the function returns at once, as CivetWeb's own does without a callback and without an
 * access_log_file. */
static void
log_access(const struct mg_connection *conn)
{
	const struct mg_request_info *ri;
	char date[64], src_addr[IP_ADDR_STR_LEN];
#if defined(REENTRANT_TIME)
	struct tm _tm;
	struct tm *tm = &_tm;
#else
	struct tm *tm;
#endif

	const char *referer;
	const char *user_agent;

	char log_buf[4096];

	if (!conn || !conn->dom_ctx) {
		return;
	}

	/* The log goes to a callback alone: without one, there is nothing to do. */
	if (conn->phys_ctx->callbacks.log_access == NULL) {
		return;
	}

#if defined(REENTRANT_TIME)
	localtime_r(&conn->conn_birth_time, tm);
#else
	tm = localtime(&conn->conn_birth_time);
#endif
	if (tm != NULL) {
		strftime(date, sizeof(date), "%d/%b/%Y:%H:%M:%S %z", tm);
	} else {
		mg_strlcpy(date, "01/Jan/1970:00:00:00 +0000", sizeof(date));
	}

	ri = &conn->request_info;

	sockaddr_to_string(src_addr, sizeof(src_addr), &conn->client.rsa);
	referer = header_val(conn, "Referer");
	user_agent = header_val(conn, "User-Agent");

	mg_snprintf(conn,
	            NULL, /* Ignore truncation in access log */
	            log_buf,
	            sizeof(log_buf),
	            "%s - %s [%s] \"%s %s%s%s HTTP/%s\" %d %" INT64_FMT
	            " %s %s",
	            src_addr,
	            (ri->remote_user == NULL) ? "-" : ri->remote_user,
	            date,
	            ri->request_method ? ri->request_method : "-",
	            ri->request_uri ? ri->request_uri : "-",
	            ri->query_string ? "?" : "",
	            ri->query_string ? ri->query_string : "",
	            ri->http_version,
	            conn->status_code,
	            conn->num_bytes_sent,
	            referer,
	            user_agent);

	(void)conn->phys_ctx->callbacks.log_access(conn, log_buf);
}
