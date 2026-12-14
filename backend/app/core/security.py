import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)

def hash_password(password: str) -> str:
    """Hashes a plaintext password using Argon2id."""
    return ph.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    """Verifies a plaintext password against an Argon2id hash."""
    if not hashed:
        return False
    try:
        return ph.verify(hashed, password)
    except (VerifyMismatchError, InvalidHashError):
        return False

def generate_secure_token(nbytes: int = 32) -> str:
    """Generates a cryptographically secure hex token."""
    return secrets.token_hex(nbytes)

def hash_token(token: str) -> str:
    """Hashes an opaque token or OTP using SHA-256."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def generate_otp_code(digits: int = 6) -> str:
    """Generates a cryptographically secure 6-character mixed alphanumeric OTP."""
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    nums = "23456789"
    all_chars = letters + nums
    rng = secrets.SystemRandom()
    if digits >= 4:
        chars = [rng.choice(letters), rng.choice(letters), rng.choice(nums), rng.choice(nums)]
        chars.extend(rng.choice(all_chars) for _ in range(digits - 4))
    else:
        chars = [rng.choice(all_chars) for _ in range(digits)]
    rng.shuffle(chars)
    return "".join(chars)

def constant_time_compare(val1: str, val2: str) -> bool:
    """Compares two strings in constant time."""
    return hmac.compare_digest(val1.encode("utf-8"), val2.encode("utf-8"))
