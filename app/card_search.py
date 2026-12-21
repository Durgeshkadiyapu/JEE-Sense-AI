"""BM25 suggestions are choices only. Never generate from a fuzzy match."""

import math
import re
from collections import Counter

from app.concept_lessons import LESSONS

STOP = {
    "why",
    "what",
    "how",
    "when",
    "does",
    "explain",
    "help",
    "with",
    "and",
    "can",
    "you",
    "from",
    "the",
    "have",
    "that",
    "for",
    "about",
    "this",
    "please",
    "example",
    "are",
    "which",
}


def tokens(text):
    return [
        word for word in re.findall(r"[a-z]+", text.lower()) if len(word) > 2 and word not in STOP
    ]


DOCS = [
    (
        card,
        Counter(
            tokens(
                " ".join(
                    [card["topic"]] * 3 + card["aliases"] + [card["explanation"], card["example"]]
                )
            )
        ),
    )
    for card in LESSONS
]
DF = Counter(word for _, doc in DOCS for word in doc)
AVG = sum(sum(doc.values()) for _, doc in DOCS) / len(DOCS)


def suggestions(body):
    terms = set(tokens(body.question)) & DF.keys()
    ranked = []
    for card, doc in DOCS:
        if (body.subject and card["subject"] != body.subject) or (
            body.chapterId and card["chapterId"] != body.chapterId
        ):
            continue
        length = sum(doc.values())
        score = sum(
            math.log1p((len(DOCS) - DF[t] + 0.5) / (DF[t] + 0.5))
            * doc[t]
            * 2.2
            / (doc[t] + 1.2 * (0.25 + 0.75 * length / AVG))
            for t in sorted(terms)
        )
        if score > 0:
            ranked.append((-score, card["topic"]))
    return [name for _, name in sorted(ranked)[:3]]
