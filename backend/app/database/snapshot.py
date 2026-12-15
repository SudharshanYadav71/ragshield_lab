"""Offline, encrypted SQLite snapshots for small deployments."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from cryptography.fernet import Fernet


def snapshot(source, destination, *, restore=False):
    cipher = Fernet(os.environ["RAGSHIELD_BACKUP_KEY"].encode())
    source = Path(source).resolve(strict=True)
    with closing(sqlite3.connect(":memory:")) as db:
        if restore:
            db.deserialize(cipher.decrypt(source.read_bytes()))
        else:
            with closing(
                sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
            ) as original:
                original.backup(db)
        if db.execute("pragma integrity_check").fetchone() != ("ok",):
            raise ValueError("Database integrity check failed")
        data = db.serialize()
        with Path(destination).open("xb") as output:
            output.write(data if restore else cipher.encrypt(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    snapshot(args.source, args.destination, restore=args.action == "restore")
