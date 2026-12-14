"""Firebase ID token verification without firebase-admin service-account overhead.

Verifies RS256 Firebase Auth JWTs against Google's official public X.509
certificates for `securetoken@system.gserviceaccount.com` and enforces
audience, issuer, expiration, and verified-email claims.
"""
import time
from typing import Dict, Optional, Tuple

import httpx
import jwt
from cryptography.x509 import load_pem_x509_certificate

from app.config import settings
from app.services.oauth_service import OAuthError, OAuthProfile

FIREBASE_CERTS_URL = (
    "https://www.googleapis.com/robot/v1/metadata/x509/"
    "securetoken@system.gserviceaccount.com"
)

_certs_cache: Tuple[float, Dict[str, str]] = (0.0, {})


async def _get_firebase_certs() -> Dict[str, str]:
    now = time.time()
    expires_at, cached = _certs_cache
    if cached and now < expires_at:
        return cached

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(FIREBASE_CERTS_URL)
    if resp.status_code != 200:
        if cached:
            return cached
        raise OAuthError("Unable to fetch Firebase public signing certificates.")

    certs = resp.json()
    if not isinstance(certs, dict) or not certs:
        raise OAuthError("Firebase public certificate response was invalid.")

    ttl = 3600
    cache_control = resp.headers.get("cache-control", "")
    for part in cache_control.split(","):
        part = part.strip().lower()
        if part.startswith("max-age="):
            try:
                ttl = max(60, int(part.split("=", 1)[1]))
            except ValueError:
                pass
    globals()["_certs_cache"] = (now + ttl, certs)
    return certs


async def verify_firebase_id_token(id_token: str) -> OAuthProfile:
    project_id = (settings.FIREBASE_PROJECT_ID or "").strip()
    if not project_id:
        raise OAuthError("Firebase authentication is not configured on the server.")

    try:
        unverified_header = jwt.get_unverified_header(id_token)
    except jwt.PyJWTError as exc:
        raise OAuthError("Invalid Firebase token header.") from exc

    kid = unverified_header.get("kid")
    if not kid:
        raise OAuthError("Firebase token is missing key identifier.")

    certs = await _get_firebase_certs()
    pem = certs.get(kid)
    if not pem:
        # Force refresh once in case Google rotated keys
        globals()["_certs_cache"] = (0.0, {})
        certs = await _get_firebase_certs()
        pem = certs.get(kid)
    if not pem:
        raise OAuthError("Firebase signing key not recognized.")

    try:
        cert = load_pem_x509_certificate(pem.encode("utf-8"))
        public_key = cert.public_key()
        claims = jwt.decode(
            id_token,
            public_key,
            algorithms=["RS256"],
            audience=project_id,
            issuer=f"https://securetoken.google.com/{project_id}",
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
        )
    except Exception as exc:
        raise OAuthError("Firebase token verification failed or expired.") from exc

    subject = str(claims.get("sub") or "").strip()
    email = str(claims.get("email") or "").strip().lower()
    email_verified = bool(claims.get("email_verified"))
    display_name = str(claims.get("name") or "").strip()

    if not subject or not email or not email_verified:
        raise OAuthError("Google account must have a verified email address.")

    return OAuthProfile(
        subject=subject,
        email=email,
        display_name=display_name or email.split("@")[0],
        avatar_url=None,
    )
