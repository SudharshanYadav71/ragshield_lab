"""Offline assessment retention. Audit metadata and policy history remain intact."""

import argparse
import os
from datetime import UTC, datetime, timedelta

from ..redteam.engine.scan_manager import ScanStore, scans


def expire(store, days, apply=False):
    if days < 1:
        raise ValueError("Retention must be at least one day")
    cutoff = datetime.now(UTC) - timedelta(days=days)
    old = [
        event["data"]["scan"]
        for event in store.history("scan.completed", None)
        if datetime.fromisoformat(event["time"]) < cutoff
    ]
    with store.engine.begin() as db:
        count = 0
        for start in range(0, len(old), 500):
            where = scans.c.id.in_(old[start : start + 500])
            if apply:
                count += db.execute(scans.delete().where(where)).rowcount
            else:
                count += len(
                    db.execute(
                        scans.select().with_only_columns(scans.c.id).where(where)
                    ).all()
                )
        if apply:
            store.log("retention.applied", {"days": days, "deleted": count}, db)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", required=True, type=int)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print(expire(ScanStore(os.environ["RAGSHIELD_DB"]), args.days, args.apply))
