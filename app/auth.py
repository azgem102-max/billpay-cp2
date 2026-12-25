"""Passwords and login tokens."""
import hashlib
import secrets
import threading
import time

TOKEN_SECONDS = 900
WRONG_PASSWORDS_ALLOWED = 3
# About 15 ms for one login. A real bank uses far more rounds, but then the load test would measure only this.
HASH_ROUNDS = 10_000
_SALT = secrets.token_bytes(16)   # new at every start, like the database


def hash_password(password: str) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8", "surrogatepass"), _SALT, HASH_ROUNDS)


class Tokens:
    """Who is signed in. Kept in memory, so a restart signs everybody out."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._owners: dict[str, tuple[int, float]] = {}   # token: (customer id, end time)

    def create(self, customer_id: int) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._owners[token] = (customer_id, time.monotonic() + TOKEN_SECONDS)
        return token

    def customer(self, token: str) -> int | None:
        with self._lock:
            customer_id, end = self._owners.get(token, (None, 0.0))
            if customer_id is not None and time.monotonic() >= end:
                del self._owners[token]
                return None
            return customer_id

    def remove(self, token: str) -> None:
        with self._lock:
            self._owners.pop(token, None)

    def clear(self) -> None:
        with self._lock:
            self._owners.clear()


tokens = Tokens()
