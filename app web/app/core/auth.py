import hmac
import time

import httpx
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.core.config import Settings

COOKIE = "bv_sesion"
MAX_AGE = 30 * 24 * 3600
PUBLIC_PREFIXES = ("/login", "/static/", "/health")

# Freno contra adivinar claves: por IP, 10 fallas -> 15 minutos bloqueado.
_fallas: dict[str, list[float]] = {}
MAX_FALLAS, VENTANA = 10, 15 * 60


def _serializer(s: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(s.auth_session_secret, salt="bv-login")


def make_cookie(s: Settings, user: str) -> str:
    return _serializer(s).dumps({"u": user})


def secret_ok(s: Settings) -> bool:
    # Sin una clave de sesion larga cualquiera podria fabricar la cookie: no se deja entrar a nadie.
    return len(s.auth_session_secret) >= 32


def session_user(s: Settings, cookie: str | None) -> str | None:
    if not cookie or not secret_ok(s):
        return None
    try:
        return _serializer(s).loads(cookie, max_age=MAX_AGE).get("u")
    except BadSignature:
        return None


def _igual(a: str, b: str) -> bool:
    # compare_digest con texto solo acepta ASCII: una clave con enie daba error 500
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def pilot_ok(s: Settings, token: str | None) -> bool:
    return bool(s.auth_pilot_token) and bool(token) and _igual(token, s.auth_pilot_token)


def alexa_ok(s: Settings, token: str | None) -> bool:
    return bool(s.alexa_token) and bool(token) and _igual(token, s.alexa_token)


def bloqueado(ip: str) -> bool:
    ahora = time.time()
    _fallas[ip] = [t for t in _fallas.get(ip, []) if ahora - t < VENTANA]
    return len(_fallas[ip]) >= MAX_FALLAS


def anotar_falla(ip: str) -> None:
    _fallas.setdefault(ip, []).append(time.time())


def check_login(s: Settings, user: str, password: str) -> str | None:
    """Devuelve el usuario si la clave es correcta, si no None."""
    user = (user or "").strip().lower()
    if not user or not password:
        return None
    if s.auth_shared_user and s.auth_shared_password and _igual(user, s.auth_shared_user.lower()):
        return user if _igual(password, s.auth_shared_password) else None
    admins = {e.strip().lower() for e in s.auth_admin_emails.split(",") if e.strip()}
    if user not in admins:
        return None
    try:
        r = httpx.post(f"{s.auth_store_url}/auth/customer/emailpass",
                       json={"email": user, "password": password}, timeout=10)
    except httpx.HTTPError:
        return None
    return user if r.status_code == 200 and r.json().get("token") else None
