import os
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "reconx-dev-secret-key-minimum-32-chars-long!"
    DATABASE_URL: str = "postgresql+psycopg://postgres:password@localhost:5432/reconx"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    FRONTEND_BASE_URL: str = "http://localhost:3000"
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"
    CORS_ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Allow trusted frontend origins on Vercel, Render, and local development
    CORS_ALLOWED_ORIGIN_REGEX: str = r"https?://.*(vercel\.app|onrender\.com|localhost:\d+|127\.0\.0\.1:\d+)"
    ALLOWED_HOSTS: str = "*"

    # Demo data must never be created in production. Enable only for local demos/tests.
    SEED_DEMO_DATA: bool = True
    DEMO_ACCOUNT_PASSWORD: str = "DemoPassword2026!"

    # Sessions
    SESSION_COOKIE_NAME: str = "reconx_session"
    SESSION_COOKIE_SECURE: bool = False
    SESSION_IDLE_TIMEOUT_MINUTES: int = 120
    SESSION_ABSOLUTE_TIMEOUT_HOURS: int = 24
    CSRF_COOKIE_NAME: str = "reconx_csrf"
    CSRF_HEADER_NAME: str = "X-CSRF-Token"
    CSRF_ENABLED: bool = True

    # Brute-force protection
    LOGIN_MAX_FAILED_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15

    # Application rate limiting (in-process sliding window)
    RATE_LIMIT_ENABLED: bool = True
    AUTH_RATE_LIMIT_PER_MINUTE: int = 10
    API_RATE_LIMIT_PER_MINUTE: int = 120
    TRUST_PROXY_HEADERS: bool = True

    # CAPTCHA (Cloudflare Turnstile). Disabled unless a secret is configured.
    CAPTCHA_ENABLED: bool = False
    TURNSTILE_SECRET_KEY: str = ""
    TURNSTILE_VERIFY_URL: str = "https://challenges.cloudflare.com/turnstile/v0/siteverify"

    # Email & OTP
    EMAIL_PROVIDER: str = "local"
    RESEND_API_KEY: str = ""
    BREVO_API_KEY: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    EMAIL_FROM: str = "ReconX <noreply@hepttech.com>"
    EMAIL_FROM_SUPPORT: str = "ReconX Support <support@hepttech.com>"
    EMAIL_FROM_NOTIFICATIONS: str = "ReconX Notifications <notifications@hepttech.com>"
    EMAIL_REPLY_TO: str = ""
    OTP_TTL_SECONDS: int = 300
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_MAX_ATTEMPTS: int = 5

    # OAuth & Firebase
    FIREBASE_PROJECT_ID: str = ""
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/oauth/google/callback"
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/oauth/github/callback"

    # AI
    AI_PRIMARY_PROVIDER: str = "groq"
    AI_FALLBACK_PROVIDER: str = "gemini"
    GROQ_API_KEY: str = ""
    GROQ_API_KEYS: str = ""  # Comma-separated pool of Groq keys for instant zero-delay failover
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    GEMINI_API_KEY: str = ""
    GEMINI_API_KEYS: str = ""  # Comma-separated pool of Gemini keys for instant zero-delay failover
    GEMINI_MODEL: str = "gemini-flash-lite-latest"
    AI_REQUEST_TIMEOUT_SECONDS: int = 30
    AI_MAX_RETRIES: int = 2

    # Vulnerability intelligence (NVD / OSV / CISA KEV / FIRST EPSS)
    INTEL_ENABLED: bool = True
    NVD_API_KEY: str = ""  # Free key from https://nvd.nist.gov/developers/request-an-api-key (raises rate limit 10x)
    INTEL_CACHE_TTL_HOURS: int = 24
    INTEL_HTTP_TIMEOUT_SECONDS: int = 30

    # Active verification (Nuclei, optional). Auto-detected on PATH when empty.
    NUCLEI_PATH: str = ""
    NUCLEI_RATE_LIMIT: int = 50

    # Worker
    WORKER_MAX_CONCURRENCY: int = 3
    WORKER_DEFAULT_TIMEOUT_SECONDS: int = 300
    WORKER_OUTPUT_MAX_BYTES: int = 1048576
    WORKER_HEARTBEAT_SECONDS: int = 15
    WORKER_LEASE_SECONDS: int = 60
    WORKER_POLL_INTERVAL_SECONDS: float = 1.0
    # HMAC key for worker job envelopes. Falls back to APP_SECRET_KEY so local
    # development works out of the box; set a distinct value in production.
    WORKER_JOB_SIGNING_SECRET: str = ""

    # Execution mode:
    #   "inline" - execute in API BackgroundTasks (default for local dev/tests)
    #   "worker" - enqueue to scan_jobs for standalone `python -m app.worker`
    SCAN_EXECUTION_MODE: str = "inline"

    # Scan execution backend:
    #   "auto"   - WSL Kali on Windows when installed, native Python otherwise
    #   "native" - always run the engine with the current Python interpreter
    #   "wsl"    - prefer WSL Kali, fall back to native when unavailable
    SCAN_EXECUTION_BACKEND: str = "auto"

    # Storage
    STORAGE_DIR: str = os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage")

    # Admin panel path (configurable for obscurity)
    # Default: "admin" - change to a random string in production for path obscurity
    # Example: "a3f9-admin-panel-x7k2"
    ADMIN_PATH_PREFIX: str = "admin"
    
    # Admin panel IP allowlist (comma-separated CIDR notation)
    # Empty = no IP restriction (only role-based access)
    # Example: "10.0.0.0/8,192.168.1.0/24,203.0.113.0/24"
    ADMIN_IP_ALLOWLIST: str = ""

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() in ("production", "prod")

    @property
    def worker_job_signing_secret(self) -> str:
        return self.WORKER_JOB_SIGNING_SECRET or self.APP_SECRET_KEY

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def cors_origin_regex(self) -> Optional[str]:
        value = self.CORS_ALLOWED_ORIGIN_REGEX.strip()
        return value or None

    @property
    def allowed_hosts_list(self) -> List[str]:
        hosts = [host.strip() for host in self.ALLOWED_HOSTS.split(",") if host.strip()]
        return hosts or ["*"]

    @property
    def cookie_samesite(self) -> str:
        # Cross-site cookies are only needed when the API lives on a different
        # registrable domain than the frontend. Prefer same-site (Lax) whenever
        # possible; CSRF tokens protect state-changing requests either way.
        return "none" if self.SESSION_COOKIE_SECURE else "lax"

    @property
    def groq_keys_list(self) -> List[str]:
        keys = []
        if self.GROQ_API_KEYS:
            keys.extend([k.strip() for k in self.GROQ_API_KEYS.split(",") if k.strip()])
        if self.GROQ_API_KEY:
            for k in self.GROQ_API_KEY.split(","):
                k_clean = k.strip()
                if k_clean and k_clean not in keys:
                    keys.append(k_clean)
        return keys

    @property
    def gemini_keys_list(self) -> List[str]:
        keys = []
        if self.GEMINI_API_KEYS:
            keys.extend([k.strip() for k in self.GEMINI_API_KEYS.split(",") if k.strip()])
        if self.GEMINI_API_KEY:
            for k in self.GEMINI_API_KEY.split(","):
                k_clean = k.strip()
                if k_clean and k_clean not in keys:
                    keys.append(k_clean)
        return keys

    @property
    def admin_ip_allowlist_cidrs(self) -> List[str]:
        return [cidr.strip() for cidr in self.ADMIN_IP_ALLOWLIST.split(",") if cidr.strip()]

    def validate_production_config(self) -> List[str]:
        """Validate critical security settings when running in production.

        Raises RuntimeError if unsafe defaults are enabled in production, and
        returns non-fatal configuration warnings (e.g., wildcard ALLOWED_HOSTS).
        """
        warnings: List[str] = []
        if not self.is_production:
            return warnings

        if self.APP_SECRET_KEY == "reconx-dev-secret-key-minimum-32-chars-long!" or len(self.APP_SECRET_KEY) < 32:
            raise RuntimeError(
                "Refusing production startup with default or short APP_SECRET_KEY."
            )
        if self.SEED_DEMO_DATA:
            raise RuntimeError(
                "Refusing production startup with SEED_DEMO_DATA=true."
            )
        if not self.SESSION_COOKIE_SECURE:
            raise RuntimeError(
                "Refusing production startup with SESSION_COOKIE_SECURE=false."
            )
        if self.ALLOWED_HOSTS.strip() == "*":
            warnings.append("ALLOWED_HOSTS is set to '*' in production; restrict to explicit hostnames.")
        return warnings

settings = Settings()
