"""Recompute the offline preview sensitivity check on archived employee replies."""

import json

from backend.app.research.answer_preview import review
from backend.app.research.employee_study import PLAIN
from validation.online import load


def verify():
    return review(load(PLAIN))


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
