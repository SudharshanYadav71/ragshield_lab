"""Key custody for the linked local workspace, independent of OpenRouter."""

import os
import secrets
from hashlib import sha256
from pathlib import Path

from cryptography.fernet import Fernet


def assessment_key(workspace: Path) -> bytes:
    legacy = workspace / "data.key"
    configured = os.getenv("NORTHSTAR_DATA_KEY_FILE")
    if configured:
        path = Path(configured).resolve(strict=True)
        if path.is_relative_to(workspace.resolve()):
            raise RuntimeError("Mount the assessment key outside the workspace")
        key = path.read_bytes().strip()
        Fernet(key)
        if legacy.exists() and not secrets.compare_digest(
            key, legacy.read_bytes().strip()
        ):
            raise RuntimeError("Configured key differs from existing workspace key")
        return key
    if os.name != "nt":
        raise RuntimeError(
            "Set NORTHSTAR_DATA_KEY_FILE to an externally mounted Fernet key"
        )
    import win32crypt

    identity = sha256(str(workspace.resolve()).casefold().encode()).hexdigest()
    folder = Path(os.environ["LOCALAPPDATA"]) / "RAGShield" / "Keys"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (identity + ".dpapi")
    old = legacy.read_bytes().strip() if legacy.exists() else None
    if not target.exists():
        if old is None and (
            (workspace / "assessments.db").exists()
            or os.getenv("NORTHSTAR_ASSESSMENT_DB")
        ):
            raise RuntimeError(
                "Missing assessment key. Restore the original key before opening this database."
            )
        value = old if old is not None else Fernet.generate_key()
        Fernet(value)
        blob = win32crypt.CryptProtectData(
            value, "Northstar assessments", None, None, None, 1
        )
        with target.open("xb") as output:
            output.write(blob)
            output.flush()
            os.fsync(output.fileno())
        if not secrets.compare_digest(
            value,
            win32crypt.CryptUnprotectData(target.read_bytes(), None, None, None, 1)[1],
        ):
            raise RuntimeError("Key protection verification failed")
    key = win32crypt.CryptUnprotectData(target.read_bytes(), None, None, None, 1)[1]
    Fernet(key)
    if old is not None:
        if not secrets.compare_digest(old, key):
            raise RuntimeError(
                "Protected assessment key differs from original. Migration stopped."
            )
        # Identity and bytes were verified before retiring the plaintext copy.
        legacy.unlink()
    return key
