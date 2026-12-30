import json
from pathlib import Path

from validation.public_holds import sensitivity


def test_all_starts_from_both_archives_keep_singletons_out_of_recall():
    root = Path(__file__).resolve().parents[1] / "docs/evidence-defence"

    def audit(file):
        return sensitivity(json.loads((root / file).read_text(encoding="utf-8")))

    comparison = audit("public-holds.json")
    assert comparison == audit("public-holds-repeat.json")
    primary = comparison["primary"]
    assert (primary["settings"], primary["starts"]) == (24, 151)
    assert primary["mean_recall_pct"]["8"] == {
        "fixed": 19.58,
        "static": 52.84,
        "feedback": 63.7,
    }
    extra = comparison["additional"]
    assert (extra["settings"], extra["starts"]) == (7, 19)
    assert extra["no_extra_holds"] == ["training"]
    assert set(extra["mean_recall_pct"]) == {"3", "8"}
