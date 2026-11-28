"""Per-dataset login.

A dataset's config file may hold one username and password:

    "login": { "username": "lab", "password_hash": "pbkdf2_sha256$600000$<salt>$<hash>" }
    "login": { "username": "lab", "password": "plain text" }        (works, but prefer the hash)

Clients send them with HTTP Basic authentication (`curl -u`, `requests`/erddapy `auth=`,
or the browser's own password prompt).  A dataset without "login" is public.
"""
from __future__ import annotations

import base64
import functools
import hashlib
import hmac
import os
from dataclasses import dataclass

ITERATIONS = 600_000


@dataclass(frozen=True)
class Login:
    username: str
    password: str | None = None  # plain text
    password_hash: str | None = None  # pbkdf2_sha256$iterations$salt$hash (base64)

    def accepts(self, credentials: tuple[str, str] | None) -> bool:
        if credentials is None:
            return False
        user, password = credentials
        user_ok = hmac.compare_digest(user.encode("utf-8"), self.username.encode("utf-8"))
        if self.password_hash:
            pw_ok = _verify(self.password_hash, hashlib.sha256(password.encode("utf-8")).digest())
        else:
            pw_ok = hmac.compare_digest(password.encode("utf-8"), (self.password or "").encode("utf-8"))
        return user_ok and pw_ok


def parse_login(value, dataset_id: str) -> Login | None:
    if value is None:
        return None
    if not isinstance(value, dict) or not value.get("username"):
        raise ValueError(f'dataset {dataset_id}: "login" needs a "username"')
    if ":" in value["username"]:
        raise ValueError(f"dataset {dataset_id}: a login username can't contain ':'")
    plain, hashed = value.get("password"), value.get("password_hash")
    if bool(plain) == bool(hashed):
        raise ValueError(f'dataset {dataset_id}: "login" needs either "password" or '
                         '"password_hash" (not both)')
    if hashed:
        parts = hashed.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256" or not parts[1].isdigit():
            raise ValueError(f"dataset {dataset_id}: password_hash must come from "
                             "`python -m tabledap_aws.cli hash-password`")
    return Login(str(value["username"]), plain, hashed)


def hash_password(password: str, iterations: int = ITERATIONS, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    pre = hashlib.sha256(password.encode("utf-8")).digest()
    digest = hashlib.pbkdf2_hmac("sha256", pre, salt, iterations)
    b64 = lambda b: base64.b64encode(b).decode("ascii")  # noqa: E731
    return f"pbkdf2_sha256${iterations}${b64(salt)}${b64(digest)}"


@functools.lru_cache(maxsize=256)
def _verify(spec: str, pre: bytes) -> bool:
    """Checked once per (hash, password) per container: PBKDF2 is slow on purpose."""
    try:
        _, iterations, salt, expected = spec.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", pre, base64.b64decode(salt), int(iterations))
        return hmac.compare_digest(digest, base64.b64decode(expected))
    except (ValueError, TypeError):
        return False


def basic_credentials(headers: dict) -> tuple[str, str] | None:
    """(username, password) from an `Authorization: Basic ...` header, else None."""
    value = headers.get("authorization", "")
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "basic" or not token.strip():
        return None
    try:
        raw = base64.b64decode(token.strip(), validate=True)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("iso-8859-1")
    except ValueError:
        return None
    user, sep, password = text.partition(":")
    return (user, password) if sep else None
