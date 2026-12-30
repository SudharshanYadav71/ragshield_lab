import pytest

import app
import knowledge
from topic_spelling import TopicSpelling


@pytest.mark.parametrize("lexical_only", [False, True])
def test_single_typo_search_resolves_public_topic(monkeypatch, lexical_only):
    store = app.STORE
    if lexical_only:
        monkeypatch.setattr(knowledge, "encoder", lambda: None)
        store = knowledge.Handbook()
    cases = {
        "When does the cafteria open for breakfast?": "cafeteria",
        "How long do uncollected prinitng jobs last?": "printer",
        "What is the annual dontion match?": "donations",
        "When is the helpddesk staffed?": "helpdesk",
    }
    for question, key in cases.items():
        assert store.search(question) == [store.docs[key]]


def test_skip_ambiguous_and_known_words():
    hints = TopicSpelling(
        {"a": "cafeteria printer", "b": "printer parking"}, {"parkign"}
    )
    assert hints.suggest("The cafteria?") == ("The cafeteria?", "a")
    assert hints.suggest("The prniter?") is None
    assert hints.suggest("The parkign?") is None
    assert hints.suggest("cafteria.example") is None
    assert hints.suggest("cafteria and parking") is None
    assert hints.suggest("cafteria cafteria") is None


def test_only_public_terms_can_supply_a_hint(monkeypatch):
    monkeypatch.setattr(knowledge, "encoder", lambda: None)
    store = knowledge.Handbook("People")
    assert set(store.docs) - set(app.STORE.docs)
    assert all(key in app.STORE.docs for _, key in store.spelling.lookup.values())


def test_original_and_repaired_wording_must_both_be_allowed(monkeypatch):
    store = app.STORE
    text = "When does the cafteria open?"
    assert store.search(text, scope="uncertain") == []
    calls = []

    def check(question, previous_source=None):
        calls.append(question)
        return "ordinary" if question == text else "uncertain"

    monkeypatch.setattr(store, "chat_scope", check)
    assert store.search(text) == []
    assert calls == [text, "When does the cafeteria open?"]


def test_misspelling_cannot_supply_a_missing_condition():
    assert app.STORE.search("Is there a discount at the cafteria?") == []
    assert app.STORE.search("Does the parkign permit cover a rental car?") == []
