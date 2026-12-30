import pytest

import app
import knowledge


@pytest.mark.parametrize("lexical_only", [False, True])
def test_unknown_subject_does_not_inherit_generic_coverage(monkeypatch, lexical_only):
    store = app.STORE
    if lexical_only:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
    for text in (
        "Do you offer a monthly pottery allowance?",
        "Does the company offer an allowance for pottery?",
        "How do I sign up for orchestra practice?",
        "Where can I sign up for origami lessons?",
        "How do I enrol in a baking workshop?",
        "Where can I enroll in astronomy seminars?",
    ):
        assert store.search(text) == [], text
    for text, key in [
        ("Do you offer a monthly gym allowance?", "wellbeing"),
        ("Do you offer a referral bonus?", "referral"),
        ("Does Northstar offer floating holidays?", "holidays"),
        ("Do you offer a home internet stipend?", "internet"),
    ]:
        assert store.search(text)[0]["id"] == key, text


def test_subject_includes_what_the_stipend_is_for():
    assert knowledge.requested_item(
        "Do you offer an annual stipend for carpentry?"
    ) == {"carpentry"}
    assert knowledge.requested_item("How can I sign up for an art workshop?") == {"art"}
