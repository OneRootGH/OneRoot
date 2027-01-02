"""Password storage, sign-in throttling, and cross-site request checks."""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable, Mapping
from threading import Lock
from urllib.parse import urlsplit

from werkzeug.security import check_password_hash, generate_password_hash


_LEGACY_PREFIX = "sha256:"
_MODERN_PREFIXES = ("scrypt:", "pbkdf2:")
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


def _normalize_password(value: str) -> str:
    # Existing passwords were saved with surrounding and repeated spaces collapsed.
    return " ".join(str(value or "").split())


def hash_password(password: str) -> str:
    """Return a slow, individually salted hash."""
    return generate_password_hash(_normalize_password(password), method="scrypt")


# Checked when an account does not exist, so response time does not reveal usernames.
_UNKNOWN_ACCOUNT_HASH = hash_password("no-such-account")


def verify_password(raw_password: str, stored_hash: str) -> bool:
    """Check a password against the current format or either older OneRoot format."""
    stored = str(stored_hash or "").strip()
    candidate = _normalize_password(raw_password)
    if not stored or not candidate:
        check_password_hash(_UNKNOWN_ACCOUNT_HASH, candidate)
        return False
    if stored.startswith(_MODERN_PREFIXES):
        return check_password_hash(stored, candidate)
    if stored.startswith(_LEGACY_PREFIX):
        candidate = f"{_LEGACY_PREFIX}{hashlib.sha256(candidate.encode('utf-8')).hexdigest()}"
    return hmac.compare_digest(candidate.encode("utf-8"), stored.encode("utf-8"))


def password_needs_upgrade(stored_hash: str) -> bool:
    return not str(stored_hash or "").strip().startswith(_MODERN_PREFIXES)


class LoginThrottle:
    """Limit sign-in attempts in a sliding window.

    Counts live in this process, so each app instance keeps its own and a restart
    clears them. The connection and account totals are deliberately much higher than
    the per-person limit because staff at the counter share one internet address.
    """

    def __init__(
        self,
        *,
        per_person: int = 5,
        per_total: int = 50,
        window_seconds: int = 15 * 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.per_person = per_person
        self.per_total = per_total
        self.window_seconds = window_seconds
        self._clock = clock
        self._attempts: dict[tuple[str, ...], list[float]] = {}
        self._lock = Lock()

    def _limits(self, scope: str, username: str, address: str) -> dict[tuple[str, ...], int]:
        return {
            ("person", scope, username, address): self.per_person,
            ("account", scope, username): self.per_total,
            ("address", address): self.per_total,
        }

    def attempt(self, scope: str, username: str, address: str) -> bool:
        """Count an attempt before its password is checked; False means refuse it."""
        limits = self._limits(scope, username, address)
        now = self._clock()
        with self._lock:
            cutoff = now - self.window_seconds
            self._attempts = {
                key: recent
                for key, times in self._attempts.items()
                if (recent := [moment for moment in times if moment > cutoff])
            }
            if any(len(self._attempts.get(key, ())) >= limit for key, limit in limits.items()):
                return False
            for key in limits:
                self._attempts.setdefault(key, []).append(now)
            return True

    def succeeded(self, scope: str, username: str, address: str) -> None:
        """Forget this person's failures and do not count the success against the totals."""
        with self._lock:
            for key in self._limits(scope, username, address):
                if key[0] == "person":
                    self._attempts.pop(key, None)
                elif self._attempts.get(key):
                    self._attempts[key].pop()


def client_address(headers: Mapping[str, str], remote_addr: str | None) -> str:
    # DigitalOcean App Platform sets this header; remote_addr there is its proxy.
    return (headers.get("DO-Connecting-IP") or remote_addr or "unknown").strip()


def is_cross_site_request(method: str, headers: Mapping[str, str], host: str) -> bool:
    """Detect a state-changing browser request started by another website.

    Browsers attach these headers themselves, so a page elsewhere cannot fake them.
    Requests with neither header do not come from a current browser's form or script.
    """
    if method in SAFE_METHODS:
        return False
    fetch_site = headers.get("Sec-Fetch-Site")
    if fetch_site:
        return fetch_site not in {"same-origin", "none"}
    origin = headers.get("Origin")
    if origin:
        return urlsplit(origin).netloc.lower() != host.lower()
    return False
