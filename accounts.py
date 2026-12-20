"""Local employee directory. Accounts can only be provisioned from this CLI."""

import argparse
import getpass
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path

from fastapi import HTTPException

DB = Path(__file__).resolve().parent / ".local" / "employees.db"
DEPARTMENTS = (
    "People",
    "Finance",
    "IT services",
    "Engineering",
    "Workplace",
    "Security",
)
sessions = {}


def connect():
    DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(DB)
    db.execute(
        "CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, department TEXT, salt BLOB, digest BLOB, revision TEXT)"
    )
    return db


def digest(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=3, dklen=32, maxmem=64 * 1024**2
    )


def provision(name, department, password):
    if (
        department not in DEPARTMENTS
        or not re.fullmatch("[a-z][a-z0-9._-]{2,47}", name)
        or not 14 <= len(password) <= 128
    ):
        raise ValueError(
            "Use a valid department, lowercase username (3–48 characters) and 14–128 character password."
        )
    salt = os.urandom(16)
    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO users VALUES (?,?,?,?,?)",
            (name, department, salt, digest(password, salt), secrets.token_hex(16)),
        )


def authenticate(name, password):
    with connect() as db:
        row = db.execute(
            "SELECT salt,digest,revision FROM users WHERE name=?", (name,)
        ).fetchone()
    actual = digest(password, row[0] if row else bytes(16))
    if not row or not hmac.compare_digest(actual, row[1]):
        raise HTTPException(401, "Invalid employee credentials.")
    now = time.monotonic()
    for token, (_, _, expiry) in list(sessions.items()):
        if expiry <= now:
            sessions.pop(token, None)
    token = secrets.token_urlsafe(32)
    sessions[token] = (name, row[2], now + 1800)
    return token


def profile(token):
    session = sessions.get(token)
    if session and session[2] > time.monotonic():
        with connect() as db:
            row = db.execute(
                "SELECT department FROM users WHERE name=? AND revision=?", session[:2]
            ).fetchone()
        if row and row[0] in DEPARTMENTS:
            return session[0], row[0]
    sessions.pop(token, None)
    raise HTTPException(401, "Employee session expired. Sign in again.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("name")
    cli.add_argument("department", choices=DEPARTMENTS)
    args = cli.parse_args()
    pw = getpass.getpass("New password (14 to 128 characters) ")
    if pw != getpass.getpass("Repeat password "):
        raise SystemExit("Passwords differ.")
    provision(args.name, args.department, pw)
    print("Account saved. Prior sessions invalidated.")
