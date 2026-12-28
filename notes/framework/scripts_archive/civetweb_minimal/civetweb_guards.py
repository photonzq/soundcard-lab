"""Which preprocessor conditions enclose each function of civetweb.c that matters for a minimal gateway build.

Prints, for every function definition named below (CivetWeb writes the name at the start of its own line), the
stack of #if/#ifdef/#ifndef/#elif/#else conditions that encloses it, and evaluates that stack for the gateway's
switches (gateway/CMakeLists.txt: NO_SSL USE_WEBSOCKET NO_CGI NO_CACHING USE_IPV6) alone and with NO_FILES and/or
NO_FILESYSTEMS added. Conditions on macros the script does not know (the platform's, OpenSSL's) are printed and
counted as unknown, not guessed. Also lists every line that calls md5_* or mg_md5 with its enclosing function and
conditions. Static reading only; nothing is compiled.
Argument: the path of civetweb.c.
"""
import re
import sys

FUNCS = [
    "mg_md5", "check_password_digest", "open_auth_file", "read_auth_file", "authorize", "check_authorization",
    "is_authorized_for_put", "mg_check_digest_access_authentication", "mg_modify_passwords_file",
    "mg_modify_passwords_file_ha1", "send_authorization_request", "mg_send_digest_access_authentication_request",
    "handle_propfind", "dav_lock_file", "dav_unlock_file", "dav_proppatch", "mkcol", "put_file", "delete_file",
    "handle_directory_request", "handle_static_file_request", "handle_file_based_request", "mg_send_file",
    "mg_send_file_body", "mg_send_mime_file", "mg_send_mime_file2", "send_file_data", "handle_request",
    "send_websocket_handshake", "handle_websocket_request", "mg_get_var", "mg_get_var2", "mg_read", "mg_write",
    "mg_printf", "mg_get_header", "mg_set_request_handler", "mg_set_websocket_handler", "mg_start", "mg_stop",
    "mg_init_library", "mg_exit_library", "mg_get_request_info", "mg_lock_connection", "mg_unlock_connection",
    "mg_close_connection", "mg_set_user_connection_data", "mg_get_user_connection_data", "get_random",
    "mg_get_builtin_mime_type", "gmt_time_string", "mg_fopen", "mg_stat", "lua_or_ssi", "handle_ssi_file_request",
]

BASE = {"NO_SSL", "USE_WEBSOCKET", "NO_CGI", "NO_CACHING", "USE_IPV6"}
CASES = [("gateway now", BASE), ("+NO_FILES", BASE | {"NO_FILES"}), ("+NO_FILESYSTEMS", BASE | {"NO_FILESYSTEMS"}),
         ("+both", BASE | {"NO_FILES", "NO_FILESYSTEMS"})]
KNOWN = {"NO_SSL", "USE_WEBSOCKET", "NO_CGI", "NO_CACHING", "USE_IPV6", "NO_FILES", "NO_FILESYSTEMS", "USE_LUA",
         "USE_DUKTAPE", "USE_ZLIB", "USE_HTTP2", "USE_MBEDTLS", "USE_SERVER_STATS", "USE_TIMERS", "USE_X_DOM_SOCKET",
         "NO_SSL_DL", "MG_EXPERIMENTAL_INTERFACES", "USE_4_CGI", "MG_LEGACY_INTERFACE", "NO_NONCE_CHECK"}


def evaluate(cond, defs):
    """True/False when every macro is known, None otherwise."""
    expr = cond
    unknown = False

    def rep(m):
        nonlocal unknown
        name = m.group(1)
        if name not in KNOWN:
            unknown = True
        return " True " if name in defs else " False "
    expr = re.sub(r"defined\s*\(\s*(\w+)\s*\)", rep, expr)
    expr = re.sub(r"defined\s+(\w+)", rep, expr)
    expr = expr.replace("&&", " and ").replace("||", " or ")
    expr = re.sub(r"!(?!=)", " not ", expr)
    if re.search(r"[A-Za-z_]\w*", re.sub(r"\b(True|False|and|or|not)\b", "", expr)):
        return None
    if unknown:
        return None
    try:
        return bool(eval(expr, {}, {}))
    except Exception:
        return None


def stack_value(stack, defs):
    vals = [evaluate(c, defs) for c in stack]
    if any(v is False for v in vals):
        return "removed"
    if any(v is None for v in vals):
        return "unknown"
    return "kept"


def main():
    lines = open(sys.argv[1], encoding="utf-8", errors="replace").read().split("\n")
    stack = []          # list of [condition text of the current branch, list of earlier branch conditions]
    func_at = {}
    current = None
    calls = []
    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        m = re.match(r"#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)", s)
        if m:
            kind, rest = m.group(1), re.sub(r"/\*.*?\*/|//.*", "", m.group(2)).strip()
            if kind == "if":
                stack.append([rest, []])
            elif kind == "ifdef":
                stack.append([f"defined({rest})", []])
            elif kind == "ifndef":
                stack.append([f"!defined({rest})", []])
            elif kind == "elif":
                top = stack[-1]
                top[1].append(top[0])
                top[0] = " && ".join([f"!({c})" for c in top[1]] + [f"({rest})"])
            elif kind == "else":
                top = stack[-1]
                top[1].append(top[0])
                top[0] = " && ".join(f"!({c})" for c in top[1])
            elif kind == "endif":
                stack.pop()
            continue
        fm = re.match(r"^([A-Za-z_]\w*)\(", raw)
        if fm and i > 1 and lines[i - 2].strip() and not lines[i - 2].rstrip().endswith(";"):
            current = fm.group(1)
            if current in FUNCS and current not in func_at:
                func_at[current] = (i, [c for c, _ in stack])
        if re.search(r"\b(md5_init|md5_append|md5_finish|mg_md5)\s*\(", raw) and not fm:
            calls.append((i, current, [c for c, _ in stack]))
    print("function | line | " + " | ".join(n for n, _ in CASES) + " | enclosing conditions")
    for f in FUNCS:
        if f not in func_at:
            print(f"{f} | not defined at line start |")
            continue
        ln, st = func_at[f]
        vals = [stack_value(st, d) for _, d in CASES]
        print(f"{f} | {ln} | " + " | ".join(vals) + " | " + (" ;; ".join(st) if st else "(none)"))
    print()
    print("md5 calls: line | in function | " + " | ".join(n for n, _ in CASES) + " | enclosing conditions")
    for ln, fn, st in calls:
        vals = [stack_value(st, d) for _, d in CASES]
        print(f"{ln} | {fn} | " + " | ".join(vals) + " | " + (" ;; ".join(st) if st else "(none)"))


if __name__ == "__main__":
    main()
