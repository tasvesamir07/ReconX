"""Tests for the scope-pinned engine HTTP client and Response helpers."""
import http.server
import socket
import threading

import pytest

from app.workers.engine import http as engine_http
from app.workers.engine.http import HttpClient, Response, ScopeError


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # silence test output
        pass

    def _send(self, status, headers=None, body=b""):
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self._send(
                200,
                {"Content-Type": "text/html", "Set-Cookie": "a=1", "X-Multi": "one"},
                b"<html>home</html>",
            )
        elif self.path == "/final":
            self._send(200, body=b"final page")
        elif self.path == "/redirect":
            self._send(302, {"Location": "/final"})
        elif self.path == "/offscope":
            self._send(302, {"Location": "http://offscope.invalid/final"})
        elif self.path == "/multi":
            self._send(
                200,
                {"Set-Cookie": "a=1", "X-Multi": "one"},
                b"multi",
            )
        elif self.path == "/query?x=1":
            self._send(200, body=b"query")
        else:
            self._send(404, body=b"missing")

    def do_HEAD(self):
        self._send(200, {"Content-Type": "text/plain"}, b"ignored")

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        payload = self.rfile.read(length)
        if self.path == "/see-other":
            self._send(303, {"Location": "/final"})
        else:
            self._send(200, body=b"posted:" + payload)


@pytest.fixture(scope="module")
def server():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def client(server):
    return HttpClient("127.0.0.1", timeout=5.0, min_interval=0.0)


def url(server, path):
    return f"http://127.0.0.1:{server.server_address[1]}{path}"


# ── Response helpers ──────────────────────────────────────────────────────

def test_response_helpers():
    resp = Response("https://example.com/", "GET")
    resp.status = 200
    resp.headers = [("content-type", "text/html"), ("set-cookie", "a=1"), ("set-cookie", "b=2"), ("x-multi", "one"), ("x-multi", "two")]
    resp.body = b"h\xc3\xa9llo"
    assert resp.header("Content-Type") == "text/html"
    assert resp.headers_all("SET-COOKIE") == ["a=1", "b=2"]
    mapping = resp.header_map()
    assert mapping["set-cookie"] == "b=2"  # cookies are never merged
    assert mapping["x-multi"] == "one, two"
    assert resp.text == "héllo"
    assert resp.ok is True
    assert resp.summary()["status"] == 200
    assert resp.summary()["length"] == 6


def test_response_not_ok_without_status():
    resp = Response("https://example.com/", "GET")
    assert resp.ok is False
    assert resp.error is None


# ── scope handling ────────────────────────────────────────────────────────

def test_in_scope_rules(client):
    assert client.in_scope("https://127.0.0.1/") is True
    assert client.in_scope("http://127.0.0.1:8080/path") is True
    assert client.in_scope("http://127.0.0.1.evil.example/") is False
    assert client.in_scope("ftp://127.0.0.1/") is False
    assert client.in_scope("http://[::1") is False


def test_out_of_scope_request_raises(client):
    with pytest.raises(ScopeError):
        client.get("http://example.org/")


# ── live requests ─────────────────────────────────────────────────────────

def test_get_success_and_cookies(server, client):
    resp = client.get(url(server, "/"))
    assert resp.status == 200
    assert resp.error is None
    assert b"home" in resp.body
    assert resp.header("content-type") == "text/html"
    assert resp.elapsed >= 0
    assert client.request_count == 1


def test_redirects_are_followed_in_scope(server, client):
    resp = client.get(url(server, "/redirect"), follow_redirects=True)
    assert resp.status == 200
    assert resp.final_url == url(server, "/final")
    assert resp.redirect_chain == [(302, url(server, "/final"))]
    assert resp.off_scope_redirect is None


def test_redirects_are_not_followed_when_disabled(server, client):
    resp = client.get(url(server, "/redirect"))
    assert resp.status == 302
    assert resp.final_url == url(server, "/redirect")


def test_off_scope_redirect_is_recorded_not_followed(server, client):
    resp = client.get(url(server, "/offscope"), follow_redirects=True)
    assert resp.status == 302
    assert resp.off_scope_redirect == "http://offscope.invalid/final"
    assert resp.final_url == url(server, "/offscope")


def test_303_switches_to_get(server, client):
    resp = client.request(
        url(server, "/see-other"), "POST", body=b"payload", follow_redirects=True
    )
    assert resp.status == 200
    assert resp.body == b"final page"
    assert resp.method == "POST"  # the Response records the original method


def test_head_returns_no_body(server, client):
    resp = client.request(url(server, "/"), "HEAD")
    assert resp.status == 200
    assert resp.body == b""


def test_query_string_is_forwarded(server, client):
    resp = client.get(url(server, "/query?x=1"))
    assert resp.status == 200
    assert resp.body == b"query"


def test_max_body_truncates(server, client):
    resp = client.get(url(server, "/"), max_body=4)
    assert resp.body == b"<htm"


# ── transport failures ────────────────────────────────────────────────────

class FailingConnection:
    exc = None

    def __init__(self, *args, **kwargs):
        pass

    def request(self, *args, **kwargs):
        raise FailingConnection.exc

    def close(self):
        pass


def test_timeout_is_reported(monkeypatch, client):
    class Conn(FailingConnection):
        def request(self, *args, **kwargs):
            raise socket.timeout("slow")

    monkeypatch.setattr(engine_http.http.client, "HTTPConnection", Conn)
    resp = client.get("http://127.0.0.1/")
    assert resp.status is None
    assert resp.error == "timeout"


def test_connection_error_is_reported(monkeypatch, client):
    class Conn(FailingConnection):
        def request(self, *args, **kwargs):
            raise ConnectionError("refused")

    monkeypatch.setattr(engine_http.http.client, "HTTPConnection", Conn)
    resp = client.get("http://127.0.0.1/")
    assert resp.status is None
    assert "ConnectionError" in resp.error


def test_https_uses_https_connection(monkeypatch, client):
    seen = {}

    class FakeResponse:
        status = 200
        reason = "OK"

        def read(self, _limit):
            return b"secure"

        def getheaders(self):
            return [("Server", "test")]

    class Conn:
        def __init__(self, host, port, timeout, context):
            seen["host"] = host
            seen["port"] = port

        def request(self, method, path, body=None, headers=None):
            seen["path"] = path

        def getresponse(self):
            return FakeResponse()

        def close(self):
            pass

    monkeypatch.setattr(engine_http.http.client, "HTTPSConnection", Conn)
    resp = client.get("https://127.0.0.1/secure")
    assert resp.status == 200
    assert resp.body == b"secure"
    assert seen["host"] == "127.0.0.1"
    assert seen["port"] == 443
    assert seen["path"] == "/secure"
    assert resp.header("server") == "test"
