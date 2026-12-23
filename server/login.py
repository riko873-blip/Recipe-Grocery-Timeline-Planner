"""The one password the household shares, and which browsers have signed in with it.

Set or change it with `python -m server.login`. Until then nobody can sign in.
"""

import getpass
import hashlib
import hmac
import secrets
import sys
import threading
import time

from . import db

COOKIE = "meal_timeline"
STAYS = 365 * 24 * 3600  # seconds a browser stays signed in
SHORTEST = 8
TRIES = 5  # wrong passwords in a row before everyone waits
WAIT = 60  # seconds

_turn = threading.Lock()  # one password check at a time, so guesses can't be rushed in together
_wrong = 0
_wait_until = 0.0


class LoginError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _hash(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=5).hex()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def set_password(password: str) -> None:
    """Store a new password and sign every browser out."""
    if len(password) < SHORTEST:
        raise ValueError(f"Use at least {SHORTEST} characters.")
    salt = secrets.token_hex(16)
    with db.connect(write=True) as con:
        con.execute("INSERT OR REPLACE INTO login (id, salt, hash) VALUES (1, ?, ?)", (salt, _hash(password, salt)))
        con.execute("DELETE FROM sessions")


def sign_in(password: str) -> str:
    """Check the password and return a new session token."""
    global _wrong, _wait_until
    with _turn:
        left = _wait_until - time.monotonic()
        if left > 0:
            raise LoginError(429, f"Too many wrong passwords. Try again in {int(left) + 1} seconds.")
        with db.connect() as con:
            stored = con.execute("SELECT salt, hash FROM login").fetchone()
        if not stored:
            raise LoginError(409, "No password has been set yet. The README’s install steps show how.")
        if not hmac.compare_digest(_hash(password, stored["salt"]), stored["hash"]):
            _wrong += 1
            if _wrong >= TRIES:
                _wrong, _wait_until = 0, time.monotonic() + WAIT
            raise LoginError(403, "That password isn’t right.")
        _wrong = 0
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with db.connect(write=True) as con:
            # The password may have been changed while this one was being checked.
            if con.execute("SELECT hash FROM login").fetchone()["hash"] != stored["hash"]:
                raise LoginError(403, "The password was just changed. Try the new one.")
            con.execute("DELETE FROM sessions WHERE until < ?", (now,))
            con.execute("INSERT INTO sessions (token, until) VALUES (?, ?)", (_token_hash(token), now + STAYS))
        return token


def signed_in(token: str | None) -> bool:
    if not token:
        return False
    with db.connect() as con:
        found = con.execute(
            "SELECT 1 FROM sessions WHERE token = ? AND until > ?", (_token_hash(token), int(time.time()))
        ).fetchone()
    return found is not None


def sign_out(token: str) -> None:
    with db.connect(write=True) as con:
        con.execute("DELETE FROM sessions WHERE token = ?", (_token_hash(token),))


if __name__ == "__main__":
    first = getpass.getpass("New password: ")
    if first != getpass.getpass("Same password again: "):
        sys.exit("The two passwords don’t match. Nothing was changed.")
    try:
        set_password(first)
    except ValueError as problem:
        sys.exit(f"{problem} Nothing was changed.")
    print("Password saved. Everyone needs to sign in with it.")
