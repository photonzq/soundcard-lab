/* CivetWeb's error messages for the gateway, whose CivetWeb is built with NO_FILESYSTEMS and so has no error log file
 * (gateway/CMakeLists.txt; notes/framework/framework_plan.md, Section 168). civetweb.c includes this file in place of
 * its own mg_cry_internal_impl when MG_EXTERNAL_FUNCTION_mg_cry_internal_impl is defined, and without either it stops
 * the build ("Must either enable filesystems or provide a custom mg_cry_internal_impl implementation"). This is
 * CivetWeb 1.16's own mg_cry_internal_impl (MIT licence, third_party/civetweb/LICENSE.md) with its file part left out:
 * the message is formatted as there, printed when there is no connection, and otherwise handed to the server's
 * log_message callback (gateway/src/server.cpp, start_message), as there; where CivetWeb would then append it to its
 * error_log_file, an option that the gateway never sets, nothing more is done. */
static void
mg_cry_internal_impl(const struct mg_connection *conn,
                     const char *func,
                     unsigned line,
                     const char *fmt,
                     va_list ap)
{
	char buf[MG_BUF_LEN];

	/* Unused, in the RELEASE build */
	(void)func;
	(void)line;

#if defined(GCC_DIAGNOSTIC)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wformat-nonliteral"
#endif

	IGNORE_UNUSED_RESULT(vsnprintf_impl(buf, sizeof(buf), fmt, ap));

#if defined(GCC_DIAGNOSTIC)
#pragma GCC diagnostic pop
#endif

	buf[sizeof(buf) - 1] = 0;

	DEBUG_TRACE("mg_cry called from %s:%u: %s", func, line, buf);

	if (!conn) {
		puts(buf);
		return;
	}

	if (conn->phys_ctx->callbacks.log_message != NULL) {
		(void)conn->phys_ctx->callbacks.log_message(conn, buf);
	}
}
