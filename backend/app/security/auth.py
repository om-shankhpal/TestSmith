import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


COOKIE_NAME = "testsmith_session"
SESSION_DURATION_SECONDS = 12 * 60 * 60

LOGIN_WINDOW_SECONDS = 15 * 60
MAX_FAILED_ATTEMPTS = 5

_failed_attempts: dict[str, deque[float]] = defaultdict(deque)
_attempts_lock = threading.Lock()


def _get_auth_configuration() -> tuple[str, bytes, bool]:
    settings = get_settings()

    password = settings.owner_password or ""
    secret = settings.session_secret or ""

    if len(password) < 12 or len(secret.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured correctly.",
        )

    return (
        password,
        secret.encode("utf-8"),
        settings.session_cookie_secure,
    )


def _client_ip(request: Request) -> str:
    if request.client:
        return request.client.host

    return "unknown"


def _login_allowed(client_ip: str) -> bool:
    now = time.time()

    with _attempts_lock:
        attempts = _failed_attempts[client_ip]

        while attempts and now - attempts[0] >= LOGIN_WINDOW_SECONDS:
            attempts.popleft()

        return len(attempts) < MAX_FAILED_ATTEMPTS


def _record_failed_attempt(client_ip: str) -> None:
    now = time.time()

    with _attempts_lock:
        attempts = _failed_attempts[client_ip]

        while attempts and now - attempts[0] >= LOGIN_WINDOW_SECONDS:
            attempts.popleft()

        attempts.append(now)


def _clear_failed_attempts(client_ip: str) -> None:
    with _attempts_lock:
        _failed_attempts.pop(client_ip, None)


def create_session_token(secret: bytes) -> str:
    issued_at = str(int(time.time()))
    nonce = secrets.token_urlsafe(24)

    payload = f"{issued_at}.{nonce}".encode("utf-8")

    signature = hmac.new(
        secret,
        payload,
        hashlib.sha256,
    ).digest()

    encoded_signature = base64.urlsafe_b64encode(
        signature
    ).decode("ascii").rstrip("=")

    return f"{issued_at}.{nonce}.{encoded_signature}"


def verify_session_token(token: str, secret: bytes) -> bool:
    try:
        issued_at, nonce, supplied_signature = token.split(".", 2)

        timestamp = int(issued_at)

        if not nonce or timestamp > int(time.time()):
            return False

        if int(time.time()) - timestamp > SESSION_DURATION_SECONDS:
            return False

        payload = f"{issued_at}.{nonce}".encode("utf-8")

        expected_signature = hmac.new(
            secret,
            payload,
            hashlib.sha256,
        ).digest()

        expected_encoded = base64.urlsafe_b64encode(
            expected_signature
        ).decode("ascii").rstrip("=")

        return hmac.compare_digest(
            supplied_signature,
            expected_encoded,
        )

    except (ValueError, TypeError):
        return False


def authenticate_password(request: Request, supplied_password: str) -> str:
    expected_password, secret, _ = _get_auth_configuration()

    client_ip = _client_ip(request)

    if not _login_allowed(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
        )

    if not hmac.compare_digest(
        supplied_password.encode("utf-8"),
        expected_password.encode("utf-8"),
    ):
        _record_failed_attempt(client_ip)

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid password.",
        )

    _clear_failed_attempts(client_ip)

    return create_session_token(secret)


def require_authenticated_user(request: Request) -> None:
    _, secret, _ = _get_auth_configuration()

    token = request.cookies.get(COOKIE_NAME)

    if not token or not verify_session_token(token, secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )


def get_cookie_settings() -> dict:
    _, _, secure = _get_auth_configuration()

    return {
        "key": COOKIE_NAME,
        "httponly": True,
        "secure": secure,
        "samesite": "lax",
        "path": "/",
        "max_age": SESSION_DURATION_SECONDS,
    }