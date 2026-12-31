"""Evaluate direct and suggested topics separately, without sending any prompts."""
from types import SimpleNamespace

from app.card_search import suggestions
from app.concept_tutor import LESSONS, match
from scripts.mentor_probes import FOLLOW_UP, PROBES, SPOT_CHECK, UNSUPPORTED

BY_TOPIC = {card["topic"]: int(card["chapterId"]) for card in LESSONS}


def evaluate(cases):
    direct = first = three = 0
    errors = []
    for question, goal in cases:
        card = match(question)
        names = [card["topic"]] if card else suggestions(
            SimpleNamespace(question=question, subject=None, chapterId=None))
        hits = [BY_TOPIC[n] for n in names] if isinstance(goal, int) else names
        success = hits[:1] == [goal] if goal else not hits
        direct += int(bool(card) and success)
        first += int(success)
        three += int(goal in hits or success)
        if not success:
            errors.append((question, goal, names))
    return dict(total=len(cases), direct=direct, first=first, three=three, misses=errors)


if __name__ == "__main__":
    for title, cases in [
        ("Chapters", [(q, i) for i, q in enumerate(PROBES, 1)]),
        ("Conversational topics", FOLLOW_UP),
        ("Unrelated requests", [(q, None) for q in UNSUPPORTED]),
        ("Spot check", SPOT_CHECK),
    ]:
        print(title, evaluate(cases))
