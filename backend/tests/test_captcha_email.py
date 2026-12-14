"""Tests for CAPTCHA verification and e-mail providers."""
import httpx
import pytest

from app.core.exceptions import ReconXException
from app.services import captcha_service, email_service
from app.services.captcha_service import CaptchaService
from app.services.email_service import (
    LocalMailProvider,
    ResendMailProvider,
    SMTPMailProvider,
    get_mail_provider,
)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


class FakeAsyncClient:
    response = FakeResponse(payload={"success": True})
    error = None
    calls = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def post(self, url, **kwargs):
        FakeAsyncClient.calls.append((url, kwargs))
        if FakeAsyncClient.error is not None:
            raise FakeAsyncClient.error
        return FakeAsyncClient.response


@pytest.fixture(autouse=True)
def reset_fake_client():
    FakeAsyncClient.response = FakeResponse(payload={"success": True})
    FakeAsyncClient.error = None
    FakeAsyncClient.calls = []
    yield


# ── CAPTCHA ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_captcha_disabled_is_noop(monkeypatch):
    monkeypatch.setattr(captcha_service.settings, "CAPTCHA_ENABLED", False)
    await CaptchaService.verify(None)


@pytest.mark.asyncio
async def test_captcha_enabled_without_secret_fails_closed(monkeypatch):
    monkeypatch.setattr(captcha_service.settings, "CAPTCHA_ENABLED", True)
    monkeypatch.setattr(captcha_service.settings, "TURNSTILE_SECRET_KEY", "")
    with pytest.raises(ReconXException) as excinfo:
        await CaptchaService.verify("token")
    assert excinfo.value.status_code == 503


@pytest.mark.asyncio
async def test_captcha_requires_token(monkeypatch):
    monkeypatch.setattr(captcha_service.settings, "CAPTCHA_ENABLED", True)
    monkeypatch.setattr(captcha_service.settings, "TURNSTILE_SECRET_KEY", "secret")
    with pytest.raises(ReconXException) as excinfo:
        await CaptchaService.verify(None)
    assert excinfo.value.status_code == 400


@pytest.mark.asyncio
async def test_captcha_success_sends_remote_ip(monkeypatch):
    monkeypatch.setattr(captcha_service.settings, "CAPTCHA_ENABLED", True)
    monkeypatch.setattr(captcha_service.settings, "TURNSTILE_SECRET_KEY", "secret")
    monkeypatch.setattr(captcha_service.httpx, "AsyncClient", FakeAsyncClient)

    await CaptchaService.verify("token", remote_ip="203.0.113.7")

    url, kwargs = FakeAsyncClient.calls[0]
    assert url == captcha_service.settings.TURNSTILE_VERIFY_URL
    assert kwargs["data"]["response"] == "token"
    assert kwargs["data"]["remoteip"] == "203.0.113.7"


@pytest.mark.asyncio
async def test_captcha_rejection_raises(monkeypatch):
    monkeypatch.setattr(captcha_service.settings, "CAPTCHA_ENABLED", True)
    monkeypatch.setattr(captcha_service.settings, "TURNSTILE_SECRET_KEY", "secret")
    monkeypatch.setattr(captcha_service.httpx, "AsyncClient", FakeAsyncClient)
    FakeAsyncClient.response = FakeResponse(payload={"success": False})

    with pytest.raises(ReconXException) as excinfo:
        await CaptchaService.verify("token")
    assert excinfo.value.status_code == 400


@pytest.mark.asyncio
async def test_captcha_network_failure_fails_closed(monkeypatch):
    monkeypatch.setattr(captcha_service.settings, "CAPTCHA_ENABLED", True)
    monkeypatch.setattr(captcha_service.settings, "TURNSTILE_SECRET_KEY", "secret")
    monkeypatch.setattr(captcha_service.httpx, "AsyncClient", FakeAsyncClient)
    FakeAsyncClient.error = RuntimeError("network down")

    with pytest.raises(ReconXException) as excinfo:
        await CaptchaService.verify("token")
    assert excinfo.value.status_code == 503


# ── local provider / factory ──────────────────────────────────────────────

@pytest.mark.asyncio
async def test_local_provider_stores_messages():
    provider = LocalMailProvider()
    assert await provider.send_mail("user@example.com", "Subject", "Body", "<b>Body</b>") is True
    assert provider.sent_emails[-1]["to"] == "user@example.com"
    assert provider.sent_emails[-1]["html"] == "<b>Body</b>"


def test_get_mail_provider_selection(monkeypatch):
    monkeypatch.setattr(email_service.settings, "EMAIL_PROVIDER", "resend")
    monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", "re_test")
    assert isinstance(get_mail_provider(), ResendMailProvider)

    monkeypatch.setattr(email_service.settings, "EMAIL_PROVIDER", "smtp")
    monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", "")
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "smtp.example.com")
    assert isinstance(get_mail_provider(), SMTPMailProvider)

    monkeypatch.setattr(email_service.settings, "EMAIL_PROVIDER", "local")
    assert isinstance(get_mail_provider(), LocalMailProvider)

    # Configured provider without its credential falls back to local.
    monkeypatch.setattr(email_service.settings, "EMAIL_PROVIDER", "resend")
    assert isinstance(get_mail_provider(), LocalMailProvider)


# ── Resend ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_resend_provider_success_and_payload(monkeypatch):
    monkeypatch.setattr(email_service.settings, "EMAIL_FROM", "reconx@example.com")
    monkeypatch.setattr(email_service.settings, "EMAIL_REPLY_TO", "support@example.com")
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    FakeAsyncClient.response = FakeResponse(status_code=201)

    provider = ResendMailProvider("re_test")
    assert await provider.send_mail("user@example.com", "Hi", "text", "html") is True
    url, kwargs = FakeAsyncClient.calls[0]
    assert url == "https://api.resend.com/emails"
    assert kwargs["headers"]["Authorization"] == "Bearer re_test"
    assert kwargs["json"]["to"] == ["user@example.com"]
    assert kwargs["json"]["reply_to"] == "support@example.com"


@pytest.mark.asyncio
async def test_resend_provider_failure(monkeypatch):
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    FakeAsyncClient.response = FakeResponse(status_code=500, text="boom")
    provider = ResendMailProvider("re_test")
    assert await provider.send_mail("user@example.com", "Hi", "text") is False


# ── SMTP ──────────────────────────────────────────────────────────────────

class FakeSMTP:
    sent = []
    error = None

    def __init__(self, host, port, timeout):
        FakeSMTP.connection = (host, port, timeout)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def starttls(self):
        FakeSMTP.sent.append("starttls")

    def login(self, user, password):
        FakeSMTP.sent.append(("login", user, password))

    def sendmail(self, sender, recipients, message):
        FakeSMTP.sent.append(("sendmail", sender, recipients, message))
        if FakeSMTP.error is not None:
            raise FakeSMTP.error


def test_smtp_provider_sends_with_tls_and_auth(monkeypatch):
    FakeSMTP.sent = []
    FakeSMTP.error = None
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(email_service.settings, "SMTP_PORT", 587)
    monkeypatch.setattr(email_service.settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(email_service.settings, "SMTP_USER", "mailer")
    monkeypatch.setattr(email_service.settings, "SMTP_PASSWORD", "secret")
    monkeypatch.setattr(email_service.settings, "EMAIL_FROM", "reconx@example.com")
    monkeypatch.setattr(email_service.settings, "EMAIL_REPLY_TO", "support@example.com")
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)

    provider = SMTPMailProvider()
    assert provider._send_sync("user@example.com", "Hi", "text", "<b>html</b>") is True

    assert FakeSMTP.connection == ("smtp.example.com", 587, 12)
    assert "starttls" in FakeSMTP.sent
    assert ("login", "mailer", "secret") in FakeSMTP.sent
    send_call = [item for item in FakeSMTP.sent if isinstance(item, tuple) and item[0] == "sendmail"][0]
    assert send_call[1] == "reconx@example.com"
    assert send_call[2] == ["user@example.com"]
    assert "Reply-To: support@example.com" in send_call[3]


def test_smtp_provider_without_optional_settings(monkeypatch):
    FakeSMTP.sent = []
    FakeSMTP.error = None
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(email_service.settings, "SMTP_PORT", 25)
    monkeypatch.setattr(email_service.settings, "SMTP_USE_TLS", False)
    monkeypatch.setattr(email_service.settings, "SMTP_USER", "")
    monkeypatch.setattr(email_service.settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(email_service.settings, "EMAIL_FROM", "")
    monkeypatch.setattr(email_service.settings, "EMAIL_REPLY_TO", "")
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)

    provider = SMTPMailProvider()
    assert provider._send_sync("user@example.com", "Hi", "text") is True
    assert not any(item == "starttls" for item in FakeSMTP.sent)
    assert not any(isinstance(item, tuple) and item[0] == "login" for item in FakeSMTP.sent)


def test_smtp_provider_handles_errors(monkeypatch):
    FakeSMTP.sent = []
    FakeSMTP.error = RuntimeError("smtp down")
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(email_service.settings, "SMTP_PORT", 25)
    monkeypatch.setattr(email_service.settings, "SMTP_USE_TLS", False)
    monkeypatch.setattr(email_service.settings, "SMTP_USER", "")
    monkeypatch.setattr(email_service.settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(email_service.settings, "EMAIL_FROM", "")
    monkeypatch.setattr(email_service.settings, "EMAIL_REPLY_TO", "")
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)

    assert SMTPMailProvider()._send_sync("user@example.com", "Hi", "text") is False


@pytest.mark.asyncio
async def test_smtp_send_mail_uses_thread(monkeypatch):
    FakeSMTP.sent = []
    FakeSMTP.error = None
    monkeypatch.setattr(email_service.settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(email_service.settings, "SMTP_PORT", 25)
    monkeypatch.setattr(email_service.settings, "SMTP_USE_TLS", False)
    monkeypatch.setattr(email_service.settings, "SMTP_USER", "")
    monkeypatch.setattr(email_service.settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(email_service.settings, "EMAIL_FROM", "reconx@example.com")
    monkeypatch.setattr(email_service.settings, "EMAIL_REPLY_TO", "")
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)

    assert await SMTPMailProvider().send_mail("user@example.com", "Hi", "text") is True
