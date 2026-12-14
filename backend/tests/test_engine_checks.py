"""Unit tests for the deterministic scan engine checks.

These tests never touch the network: a fake HttpClient serves canned
responses so every check can be exercised deterministically.
"""
import socket
import sys
import time
import urllib.parse

import pytest

from app.workers.engine import checks
from app.workers.engine.http import Response


def make_response(url, status=200, body=b"", headers=None, error=None):
    resp = Response(url, "GET")
    resp.status = status
    resp.body = body if isinstance(body, bytes) else body.encode()
    resp.headers = [(k.lower(), v) for k, v in (headers or {}).items()]
    resp.error = error
    return resp


class FakeHttp:
    """Path-pinned HTTP client double used by every check test."""

    def __init__(self, routes=None, default=None, scope=True):
        self.routes = routes or {}
        self.default = default
        self.scope = scope
        self.calls = []
        self.last_headers = {}

    def in_scope(self, url):
        return self.scope

    def _lookup(self, url, method):
        parts = urllib.parse.urlsplit(url)
        keys = [
            f"{method} {url}",
            url,
            parts.path + (f"?{parts.query}" if parts.query else ""),
            parts.path or "/",
        ]
        for key in keys:
            if key in self.routes:
                value = self.routes[key]
                if callable(value):
                    return value(url, method)
                return value
        if self.default is not None:
            return self.default(url, method) if callable(self.default) else self.default
        return make_response(url, status=404)

    def get(self, url, **kwargs):
        self.calls.append(("GET", url))
        self.last_headers = kwargs.get("headers") or {}
        return self._lookup(url, "GET")

    def request(self, url, method, **kwargs):
        self.calls.append((method, url))
        self.last_headers = kwargs.get("headers") or {}
        return self._lookup(url, method)


def make_context(http, **overrides):
    options = dict(
        target_url="https://example.com/",
        canonical_host="example.com",
        resolved_ip="93.184.216.34",
        preset="moderate",
        http=http,
        tools={},
        deadline=time.monotonic() + 600,
        job_dir=".",
    )
    options.update(overrides)
    return checks.Context(**options)


# ── pure helpers ──────────────────────────────────────────────────────────

def test_similarity_identical_and_divergent():
    body = b"<html><body>Hello world, this is stable content.</body></html>"
    assert checks.similarity(body, body) == 1.0
    assert checks.similarity(b"", body) == 0.0
    assert 0.0 <= checks.similarity(body, b"totally different") <= 1.0
    # Volatile digits/hex are stripped, so nonce-only differences remain similar.
    assert checks.similarity(b"token 12345678 here", b"token 87654321 here") == 1.0


def test_redact_masks_key_value_lines():
    text = "DB_PASSWORD=super-secret\nnormal line\napi_key: abc123"
    redacted = checks.redact(text)
    assert "DB_PASSWORD=<redacted>" in redacted
    assert "super-secret" not in redacted
    assert "normal line" in redacted
    assert "api_key=<redacted>" in redacted


def test_org_domain_handles_two_level_suffixes():
    assert checks.org_domain("deep.sub.example.com") == "example.com"
    assert checks.org_domain("www.example.co.uk") == "example.co.uk"
    assert checks.org_domain("EXAMPLE.COM.") == "example.com"


def test_title_extraction():
    assert checks._title("<html><title> Hello   World </title></html>") == "Hello World"
    assert checks._title("no title") is None


def test_parse_cookie_flags():
    parsed = checks._parse_cookie("sessionid=abc; Secure; HttpOnly; SameSite=None")
    assert parsed["session_like"] is True
    assert parsed["secure"] is True
    assert parsed["httponly"] is True
    assert parsed["samesite"] == "None"


def test_run_tool_success_and_failure():
    code, out, err, error = checks.run_tool(
        [sys.executable, "-c", "print('hello')"], timeout=10
    )
    assert code == 0
    assert "hello" in out.lower()
    assert error is None
    code, out, err, error = checks.run_tool(["definitely-not-a-real-binary-rx"], timeout=2)
    assert code is None and error
    code, out, err, error = checks.run_tool(
        [sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.2
    )
    assert error == "timeout"


def test_find_tool_configured_and_missing_path(tmp_path):
    executable = tmp_path / "mytool"
    executable.write_text("#!/bin/sh\n")
    assert checks.find_tool("mytool", str(executable)) == str(executable)
    assert checks.find_tool("definitely-not-installed-rx") is None


# ── baseline / headers / cookies / fingerprint ────────────────────────────

def test_check_baseline_detects_catch_all():
    home = make_response(
        "https://example.com/",
        body=b"<html><title>Home</title></html>",
        headers={"server": "nginx/1.24.0"},
    )
    fake = FakeHttp(
        routes={"/": home},
        default=lambda url, method: make_response(url, status=200, body=b"same page every time"),
    )
    ctx = make_context(fake)
    data, summary = checks.check_baseline(ctx, {})
    assert data["catch_all"] is True
    assert len(data["not_found_samples"]) == 3
    assert "catch-all" in summary
    assert ctx.not_found


def test_check_baseline_standard_404():
    home = make_response("https://example.com/", body=b"<html><title>Home</title></html>")
    fake = FakeHttp(routes={"/": home}, default=lambda url, method: make_response(url, status=404))
    ctx = make_context(fake)
    data, summary = checks.check_baseline(ctx, {})
    assert data["catch_all"] is False
    assert "standard 404" in summary


def test_homepage_cached_and_url_helper():
    home = make_response("https://example.com/", body=b"ok")
    fake = FakeHttp(routes={"/": home})
    ctx = make_context(fake)
    assert ctx.home() is ctx.home()
    assert ctx.url("path") == "https://example.com/path"
    assert ctx.url("/path") == "https://example.com/path"
    assert ctx.remaining() > 0


def test_is_not_found_semantics():
    home = make_response("https://example.com/", body=b"<html>home page stable</html>")
    fake = FakeHttp(routes={"/": home})
    ctx = make_context(fake)
    ctx.homepage = home
    ctx.not_found = [make_response("https://example.com/x", status=200, body=b"<html>missing page</html>")]
    assert ctx.is_not_found(make_response("u", status=404)) is True
    assert ctx.is_not_found(make_response("u", status=410)) is True
    assert ctx.is_not_found(make_response("u", status=302)) is True
    assert ctx.is_not_found(make_response("u", status=None)) is True
    assert ctx.is_not_found(make_response("u", status=200, body=b"<html>missing page</html>")) is True
    assert ctx.is_not_found(make_response("u", status=200, body=b"<html>home page stable</html>")) is True
    assert ctx.is_not_found(make_response("u", status=200, body=b"unique content")) is False


def test_check_security_headers_missing_and_weak():
    home = make_response(
        "https://example.com/",
        body=b"<html></html>",
        headers={
            "strict-transport-security": "max-age=300",
            "content-security-policy": "script-src 'unsafe-inline'",
        },
    )
    ctx = make_context(FakeHttp(routes={"/": home}))
    data, summary = checks.check_security_headers(ctx, {})
    assert "X-Frame-Options" in data["missing"]
    assert any(item["header"] == "Strict-Transport-Security" for item in data["weak"])
    assert any(item["header"] == "Content-Security-Policy" for item in data["weak"])
    assert "Missing:" in summary


def test_check_security_headers_all_present():
    home = make_response(
        "https://example.com/",
        body=b"<html></html>",
        headers={
            "strict-transport-security": "max-age=63072000",
            "content-security-policy": "default-src 'self'; script-src 'self' 'nonce-abc'",
            "x-frame-options": "DENY",
            "x-content-type-options": "nosniff",
            "referrer-policy": "no-referrer",
            "permissions-policy": "geolocation=()",
        },
    )
    ctx = make_context(FakeHttp(routes={"/": home}))
    data, summary = checks.check_security_headers(ctx, {})
    assert data["missing"] == []
    assert data["weak"] == []
    assert summary == "Missing: none; weak: 0"


def test_check_security_headers_unreachable():
    home = make_response("https://example.com/", status=None, error="connection refused")
    ctx = make_context(FakeHttp(routes={"/": home}))
    with pytest.raises(RuntimeError):
        checks.check_security_headers(ctx, {})


def test_check_cookies_flags():
    first = make_response(
        "https://example.com/",
        headers={"set-cookie": "sessionid=abc; SameSite=None"},
    )
    home = make_response(
        "https://example.com/",
        headers={"set-cookie": "theme=dark"},
    )
    ctx = make_context(FakeHttp(routes={"/": first}))
    ctx.homepage = home
    data, summary = checks.check_cookies(ctx, {})
    issues = {item["issue"] for item in data["issues"]}
    assert "missing Secure" in issues
    assert "session cookie missing HttpOnly" in issues
    assert "SameSite=None without Secure" in issues
    assert "cookie(s)" in summary


def test_check_cors_credentialed_reflection():
    def route(url, method):
        return make_response(
            url,
            headers={
                "access-control-allow-origin": checks.PROBE_ORIGIN,
                "access-control-allow-credentials": "true",
            },
        )

    ctx = make_context(FakeHttp(default=route))
    data, summary = checks.check_cors(ctx, {})
    assert data["credentialed_reflection"] is True
    assert "credentialed origin reflection" in summary


def test_check_fingerprint_extracts_components():
    html = (
        "<html><head>"
        '<meta name="generator" content="WordPress 6.4.2">'
        '<script src="/wp-includes/js/jquery/jquery.min.js?ver=3.7.1"></script>'
        "</head><body></body></html>"
    )
    home = make_response(
        "https://example.com/",
        body=html.encode(),
        headers={
            "server": "nginx/1.24.0",
            "x-powered-by": "PHP/8.1.2",
            "x-generator": "Drupal 10",
        },
    )
    ctx = make_context(FakeHttp(routes={"/": home}))
    data, summary = checks.check_fingerprint(ctx, {"scripts": 0})
    assert data["scripts_referenced"] >= 1
    assert data["scripts_examined"] == 0
    assert isinstance(data["components"], list)
    assert "versioned component" in summary


# ── TLS / sensitive files / discovery ─────────────────────────────────────

def test_check_tls_handles_connection_failure(monkeypatch):
    def boom(*args, **kwargs):
        raise OSError("connection refused")

    monkeypatch.setattr(checks.socket, "create_connection", boom)
    ctx = make_context(FakeHttp())
    data, summary = checks.check_tls(ctx, {})
    assert data["cert_valid"] is None
    assert "handshake_error" in data
    assert "legacy_protocols" in data
    assert data["http_to_https"] in (None, True, False)


def test_check_sensitive_files_finds_env_and_git():
    home = make_response("https://example.com/", body=b"<html>home</html>")
    env_body = b"SECRET_KEY=abc\nDB_PASSWORD=xyz\n"
    git_head = b"ref: refs/heads/main\n"
    git_config = b"[core]\n\trepositoryformatversion = 0\n"
    fake = FakeHttp(
        routes={
            "/": home,
            "/.env": make_response("https://example.com/.env", body=env_body),
            "/.git/HEAD": make_response("https://example.com/.git/HEAD", body=git_head),
            "/.git/config": make_response("https://example.com/.git/config", body=git_config),
        },
        default=lambda url, method: make_response(url, status=404),
    )
    ctx = make_context(fake)
    ctx.catch_all = False
    data, summary = checks.check_sensitive_files(ctx, {"depth": "core"})
    paths = {item["path"] for item in data["exposed"]}
    assert "/.env" in paths
    assert "/.git/HEAD" in paths
    assert "2 confirmed" in summary


def test_check_sensitive_files_ignores_catch_all_pages():
    home = make_response("https://example.com/", body=b"<html>home</html>")
    fake = FakeHttp(
        routes={"/": home},
        default=lambda url, method: make_response(url, status=200, body=b"<html>not found</html>"),
    )
    ctx = make_context(fake)
    ctx.homepage = home
    ctx.catch_all = True
    data, _ = checks.check_sensitive_files(ctx, {"depth": "full"})
    assert data["exposed"] == []


def test_signature_helpers():
    ctx = make_context(FakeHttp())
    assert checks._sig_env(b"<html>no</html>", ctx) is None
    assert checks._sig_env(b"API_KEY=1\nTOKEN=2\n", ctx)
    assert checks._sig_contains("needle")(b"hay needle stack", ctx)
    assert checks._sig_contains("a", "b", all_of=True)(b"a only", ctx) is None
    assert checks._sig_magic(b"PK\x03\x04", "ZIP")(b"PK\x03\x04rest", ctx)
    assert checks._sig_magic(b"PK", "ZIP")(b"nope", ctx) is None
    assert checks._sig_sql(b"<html>CREATE TABLE</html>", ctx) is None
    assert checks._sig_sql(b"CREATE TABLE users", ctx)
    assert checks._sig_htpasswd(b"admin:$apr1$abc$def", ctx)
    assert checks._sig_htpasswd(b"<html>admin:$apr1$abc</html>", ctx) is None
    assert checks._sig_actuator_env(b'{"propertySources": []}', ctx)
    assert checks._sig_actuator_env(b"not json", ctx) is None


def test_check_directory_listing():
    home = make_response(
        "https://example.com/",
        body=b'<html><script src="/assets/app.js"></script></html>',
    )
    listing = b"<html><title>Index of /uploads</title><a href='x'>x</a></html>"
    fake = FakeHttp(
        routes={"/": home, "/uploads/": make_response("https://example.com/uploads/", body=listing)},
        default=lambda url, method: make_response(url, status=404),
    )
    ctx = make_context(fake)
    data, summary = checks.check_directory_listing(ctx, {})
    assert any(item["path"] == "/uploads/" for item in data["listed"])
    assert "1 director" in summary


def test_check_admin_interfaces_detects_login_and_auth():
    home = make_response("https://example.com/", body=b"<html>home</html>")
    login_html = b'<html><title>Login - Adminer</title><input type="password"></html>'
    generic_login = b'<html><title>Sign in</title><input type="password"></html>'
    fake = FakeHttp(
        routes={
            "/": home,
            "/manager/html": make_response(
                "https://example.com/manager/html",
                status=401,
                headers={"www-authenticate": 'Basic realm="Tomcat Manager Application"'},
            ),
            "/adminer.php": make_response("https://example.com/adminer.php", body=login_html),
            "/login": make_response("https://example.com/login", body=generic_login),
        },
        default=lambda url, method: make_response(url, status=404),
    )
    ctx = make_context(fake)
    data, summary = checks.check_admin_interfaces(ctx, {})
    assert len(data["interfaces"]) == 3
    assert len(data["management_consoles"]) == 2
    assert "/login" in ctx.login_paths
    assert "3 login/admin" in summary


def test_check_api_exposure_swagger_and_graphql():
    home = make_response("https://example.com/", body=b"<html>home</html>")
    swagger = b'{"openapi": "3.0.0", "paths": {"/a": {}, "/b": {}}}'
    graphql = b'{"data": {"__schema": {"queryType": {"name": "Query"}}}}'
    fake = FakeHttp(
        routes={
            "/": home,
            "/openapi.json": make_response("https://example.com/openapi.json", body=swagger),
            "/graphql": make_response("https://example.com/graphql", body=graphql),
        },
        default=lambda url, method: make_response(url, status=404),
    )
    ctx = make_context(fake)
    data, summary = checks.check_api_exposure(ctx, {})
    assert data["api_docs"][0]["kind"].startswith("OpenAPI")
    assert data["graphql_introspection"]
    assert "API schema" in summary


def test_check_open_redirect():
    payload = f"https://{checks.REDIRECT_PROBE_HOST}/rx"

    def route(url, method):
        split = urllib.parse.urlsplit(url)
        query = urllib.parse.parse_qs(split.query)
        if query.get("next") == [payload]:
            return make_response(url, status=302, headers={"location": payload})
        return make_response(url, status=200, body=b"home")

    ctx = make_context(FakeHttp(default=route))
    data, summary = checks.check_open_redirect(ctx, {})
    assert data["vulnerable"]
    assert "open redirect" in summary


def test_check_error_disclosure():
    home = make_response("https://example.com/", body=b"<html>clean</html>")
    leak = b"You have an error in your SQL syntax near '1''"
    fake = FakeHttp(
        routes={
            "/": home,
            "/?id=1%27%22": make_response("https://example.com/?id=1%27%22", body=leak),
        },
        default=lambda url, method: make_response(url, status=404),
    )
    ctx = make_context(fake)
    data, summary = checks.check_error_disclosure(ctx, {})
    assert any(item["type"] == "sql_error" for item in data["disclosures"])
    assert "1 error disclosure" in summary


def test_check_http_methods():
    home = make_response("https://example.com/")
    fake = FakeHttp(
        routes={
            "/": home,
            "OPTIONS https://example.com/": make_response(
                "https://example.com/",
                headers={"allow": "GET, POST, OPTIONS"},
            ),
            "TRACE https://example.com/": make_response("https://example.com/", body=b"echo"),
        }
    )
    ctx = make_context(fake)
    data, summary = checks.check_http_methods(ctx, {})
    assert data["advertised"] == ["GET", "POST", "OPTIONS"]
    assert data["trace_echo"] is False
    assert "Allow:" in summary


def test_dns_query_with_dig(monkeypatch):
    def fake_run(args, timeout, input_bytes=None):
        if "TXT" in args:
            return 0, '"v=spf1 -all"\n', "", None
        return 0, "mail.example.com.\n", "", None

    ctx = make_context(FakeHttp(), tools={"dig": "dig"})
    monkeypatch.setattr(checks, "run_tool", fake_run)
    records, err = checks.dns_query(ctx, "example.com", "MX")
    assert records == ["mail.example.com"] and err is None
    txt, _ = checks.dns_query(ctx, "example.com", "TXT")
    assert txt == ["v=spf1 -all"]


def test_dns_query_with_nslookup(monkeypatch):
    output = "example.com\tmail exchanger = 10 mail.example.com."

    def fake_run(args, timeout, input_bytes=None):
        if any("TXT" in arg for arg in args):
            return 0, '"v=spf1 ~all"', "", None
        if any("CNAME" in arg for arg in args):
            return 0, "canonical name = cdn.example.net.", "", None
        return 0, output, "", None

    ctx = make_context(FakeHttp(), tools={"nslookup": "nslookup"})
    monkeypatch.setattr(checks, "run_tool", fake_run)
    records, _ = checks.dns_query(ctx, "example.com", "MX")
    assert records == ["mail.example.com"]
    txt, _ = checks.dns_query(ctx, "example.com", "TXT")
    assert txt == ["v=spf1 ~all"]
    cname, _ = checks.dns_query(ctx, "example.com", "CNAME")
    assert cname == ["cdn.example.net"]
    a, _ = checks.dns_query(ctx, "example.com", "A")
    assert a == []


def test_dns_query_without_tools():
    ctx = make_context(FakeHttp(), tools={})
    records, err = checks.dns_query(ctx, "example.com", "A")
    assert records == [] and "no DNS tool" in err


def test_dmarc_policy_parsing():
    parsed = checks._dmarc_policy(["v=DMARC1; p=reject; sp=quarantine"])
    assert parsed["p"] == "reject"
    assert parsed["sp"] == "quarantine"
    assert checks._dmarc_policy(["v=spf1 -all"]) is None


def test_check_email_security(monkeypatch):
    responses = {
        ("example.com", "MX"): ["mail.example.com"],
        ("example.com", "TXT"): ["v=spf1 include:_spf.example.com -all"],
        ("_dmarc.example.com", "TXT"): ["v=DMARC1; p=reject"],
    }

    def fake_dns(ctx, name, rtype):
        return responses.get((name, rtype), []), None

    monkeypatch.setattr(checks, "dns_query", fake_dns)
    ctx = make_context(FakeHttp())
    data, summary = checks.check_email_security(ctx, {})
    assert data["spf_all"] == "-all"
    assert data["dmarc"]["policy"] == "reject"
    assert "DMARC: reject" in summary


def test_check_email_security_org_dmarc(monkeypatch):
    def fake_dns(ctx, name, rtype):
        mapping = {
            ("mail.example.com", "MX"): [],
            ("mail.example.com", "TXT"): [],
            ("_dmarc.mail.example.com", "TXT"): [],
            ("_dmarc.example.com", "TXT"): ["v=DMARC1; p=quarantine; sp=none"],
        }
        return mapping.get((name, rtype), []), None

    monkeypatch.setattr(checks, "dns_query", fake_dns)
    ctx = make_context(FakeHttp(), canonical_host="mail.example.com")
    data, _ = checks.check_email_security(ctx, {})
    assert data["dmarc"]["policy"] == "none"
    assert data["dmarc"]["record_at"] == "_dmarc.example.com"


def test_check_email_security_dns_failure(monkeypatch):
    monkeypatch.setattr(checks, "dns_query", lambda ctx, name, rtype: ([], "dns failed"))
    ctx = make_context(FakeHttp())
    with pytest.raises(RuntimeError):
        checks.check_email_security(ctx, {})


def test_check_subdomain_takeover(monkeypatch):
    home = make_response(
        "https://example.com/",
        body=b"There isn't a GitHub Pages site here.",
    )
    monkeypatch.setattr(
        checks, "dns_query", lambda ctx, name, rtype: (["example.github.io"], None)
    )
    ctx = make_context(FakeHttp(routes={"/": home}))
    data, summary = checks.check_subdomain_takeover(ctx, {})
    assert data["vulnerable"]
    assert "takeover-prone: 1" in summary


def test_probe_tcp_port_success():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def accept():
        conn, _ = server.accept()
        conn.sendall(b"SSH-2.0-OpenSSH_9.0\r\n")
        conn.close()

    import threading

    thread = threading.Thread(target=accept, daemon=True)
    thread.start()
    result = checks._probe_tcp_port("127.0.0.1", port, timeout=2.0)
    server.close()
    assert result is not None
    assert "OpenSSH" in result["banner"]


def test_probe_tcp_port_closed():
    assert checks._probe_tcp_port("127.0.0.1", 1, timeout=0.05) is None


def test_check_service_scan_skips_cdn():
    ctx = make_context(FakeHttp())
    ctx.cdn = "Cloudflare"
    data, summary = checks.check_service_scan(ctx, {})
    assert data["skipped"] is True
    assert "skipped (CDN)" in summary


def test_check_service_scan_socket_fallback(monkeypatch):
    def fake_probe(ip, port, timeout=0.8):
        if port == 22:
            return {
                "port": 22,
                "protocol": "tcp",
                "service": "ssh",
                "product": None,
                "version": None,
                "extrainfo": "SSH-2.0-OpenSSH_9.0",
                "banner": "SSH-2.0-OpenSSH_9.0",
            }
        return None

    monkeypatch.setattr(checks, "_probe_tcp_port", fake_probe)
    ctx = make_context(FakeHttp())
    data, summary = checks.check_service_scan(ctx, {})
    assert data["mode"] == "socket_fallback"
    assert data["open_ports"][0]["port"] == 22
    assert any(c["name"] == "OpenSSH" for c in ctx.components)


def test_check_service_scan_with_nmap(monkeypatch):
    xml = (
        "<nmaprun><host><ports><port protocol='tcp' portid='443'>"
        "<state state='open'/><service name='https' product='nginx' version='1.24'/>"
        "</port></ports></host></nmaprun>"
    )

    def fake_run(args, timeout, input_bytes=None):
        return 0, xml, "", None

    monkeypatch.setattr(checks, "run_tool", fake_run)
    ctx = make_context(FakeHttp(), tools={"nmap": "nmap"})
    data, summary = checks.check_service_scan(ctx, {"top_ports": 10, "timeout": 30})
    assert data["open_ports"]
    assert data["command"]
    assert "open port" in summary


def test_check_websocket_origin():
    fake = FakeHttp(
        default=lambda url, method: make_response(url, status=101)
    )
    ctx = make_context(fake)
    data, summary = checks.check_websocket_origin(ctx, {})
    assert len(data["cross_origin_upgrades"]) == 4
    assert "4 endpoint" in summary


def test_check_cache_poisoning_reflected_and_cached():
    fake = None

    def route(url, method):
        if "rxcb=" not in url:
            return make_response(url, body=b"home")
        if checks.CACHE_PROBE_HOST in str(fake.last_headers):
            return make_response(url, body=f"echo {checks.CACHE_PROBE_HOST}".encode())
        return make_response(url, body=b"clean")

    fake = FakeHttp(default=route)
    ctx = make_context(fake)
    data, summary = checks.check_cache_poisoning(ctx, {})
    assert data["reflected"] is True
    assert data["served_from_cache_to_clean_request"] is False
    assert "reflected: True" in summary


def test_check_subresource_integrity():
    home = make_response(
        "https://example.com/",
        body=(
            b'<html><script src="https://cdn.other.net/lib.js"></script>'
            b'<script src="https://cdn.other.net/safe.js" integrity="sha384-x"></script>'
            b'<script src="/local.js"></script></html>'
        ),
    )
    ctx = make_context(FakeHttp(routes={"/": home}))
    data, summary = checks.check_subresource_integrity(ctx, {})
    assert data["third_party_scripts"] == 2
    assert len(data["missing_integrity"]) == 1
    assert "1/2" in summary


def test_check_security_policy():
    fake = FakeHttp(
        routes={
            "/.well-known/security.txt": make_response(
                "https://example.com/.well-known/security.txt",
                body=b"Contact: mailto:security@example.com",
            ),
            "/robots.txt": make_response(
                "https://example.com/robots.txt",
                body=b"User-agent: *\nDisallow: /admin\nDisallow: /private\n",
            ),
        },
        default=lambda url, method: make_response(url, status=404),
    )
    ctx = make_context(fake)
    data, summary = checks.check_security_policy(ctx, {})
    assert data["security_txt"] is True
    assert data["robots_disallow"] == ["/admin", "/private"]
    assert "security.txt: True" in summary


def test_check_whois_missing_tool():
    ctx = make_context(FakeHttp(), tools={})
    data, summary = checks.check_whois(ctx, {})
    assert data["skipped"] is True
    assert "skipped" in summary


def test_check_whois_parses_output(monkeypatch):
    output = (
        "Registrar: Example Registrar, Inc.\n"
        "Registry Expiry Date: 2030-01-01T00:00:00Z\n"
        "DNSSEC: signedDelegation\n"
    )

    monkeypatch.setattr(checks, "run_tool", lambda *a, **k: (0, output, "", None))
    ctx = make_context(FakeHttp(), tools={"whois": "whois"})
    data, summary = checks.check_whois(ctx, {})
    assert data["registrar"] == "Example Registrar, Inc."
    assert data["dnssec"] == "signeddelegation"
    assert "Example Registrar" in summary
