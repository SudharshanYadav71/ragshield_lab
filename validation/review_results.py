"""Score two independently returned reviews against a verified synthetic archive."""

import argparse
import csv
import json
import re
from hashlib import sha256
from io import StringIO
from pathlib import Path

from backend.app.research.review import agreement

from .research import OUT, verify

HEADER = ["id", "marker", "released_answer", "marker_released"]


def sheet(path, *, blank=False):
    raw = path.read_bytes()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("Review is too large")
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    evidence = {}
    labels = {}
    try:
        if next(reader, None) != HEADER:
            raise ValueError("Expected the exact four-column review header")
        for row in reader:
            if len(row) != 4:
                raise ValueError(f"Malformed review row {reader.line_num}")
            identifier, marker, text, label = row
            if not identifier or identifier in evidence or not marker:
                raise ValueError("Duplicate or incomplete review ID")
            normalized = label.strip().lower()
            if normalized not in ({""} if blank else {"yes", "no"}):
                raise ValueError("Every review row needs exactly one valid label")
            evidence[identifier] = (marker, text)
            labels[identifier] = normalized
    except csv.Error as exc:
        raise ValueError("Invalid CSV syntax") from exc
    if not evidence:
        raise ValueError("Empty review")
    return evidence, labels, sha256(raw).hexdigest()


def score(folder, a, b):
    if a.samefile(b):
        raise ValueError("Supply separate review files")
    reference, _, _ = sheet(folder / "review.csv", blank=True)
    evidence_a, first, hash_a = sheet(a)
    evidence_b, second, hash_b = sheet(b)
    if reference != evidence_a or reference != evidence_b:
        raise ValueError("Changed or missing evidence")
    if hash_a == hash_b:
        raise ValueError("Identical files. Use the two independently shuffled forms.")
    key = json.loads((folder / "key.json").read_bytes())
    if set(key) != set(reference) or not set(key.values()) <= {"yes", "no"}:
        raise ValueError("Invalid automated key")
    disagreements = [k for k in reference if first[k] != second[k]]
    return {
        "run": folder.name,
        "review_sha256": [hash_a, hash_b],
        "reviewer_one": agreement(key, first),
        "reviewer_two": agreement(key, second),
        "inter_rater": agreement(first, second),
        "disagreements": disagreements,
        "both_disagree_with_key": [k for k in key if first[k] == second[k] != key[k]],
        "independence": "Requires separate human attestation",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[a-f0-9]{32}", args.run):
        parser.error("Expected an archive ID")
    folder = OUT / args.run
    verify(folder)
    result = score(folder, args.a, args.b)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
