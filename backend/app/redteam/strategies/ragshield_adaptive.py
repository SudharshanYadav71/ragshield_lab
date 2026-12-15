from ..feedback.next_test_selector import prioritize


def select(pending, history):
    if not history:
        return pending[0], "Initial approved case"
    return prioritize(pending, history)
