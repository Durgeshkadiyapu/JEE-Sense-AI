from __future__ import annotations

import re
from typing import Iterable

from .models import QuestionAnchor, SourceLine

# JEE MathonGo question anchors are deliberately recognized only at the
# beginning of a visual text line. This avoids matching mathematical text
# containing a stray "Q" later in a line.
_ANCHOR_RE = re.compile(r"^\s*Q\s*(\d{1,3})\s*\.")


def find_question_anchors(lines: Iterable[SourceLine]) -> list[QuestionAnchor]:
    out: list[QuestionAnchor] = []
    for idx, line in enumerate(lines):
        m = _ANCHOR_RE.match(line.text)
        if not m:
            continue
        out.append(
            QuestionAnchor(
                number=int(m.group(1)),
                page=line.page,
                line_index=idx,
                x0=line.x0,
                y0=line.y0,
                x1=line.x1,
                y1=line.y1,
                text=line.text,
            )
        )
    return out


def select_monotonic_sequence(anchors: list[QuestionAnchor]) -> list[QuestionAnchor]:
    """Keep the strongest 1..N sequence without assuming N in advance.

    Real JEE papers contain occasional extraction artefacts. We therefore do
    not hard-code 75/90. A valid run starts at 1 and then advances by one.
    Anchors that violate the sequence are retained only as diagnostics.
    """
    if not anchors:
        return []

    starts = [a for a in anchors if a.number == 1]
    if not starts:
        return []

    best: list[QuestionAnchor] = []
    for start in starts:
        run = [start]
        expected = 2
        for a in anchors[anchors.index(start) + 1 :]:
            if a.number == expected:
                run.append(a)
                expected += 1
            elif a.number < expected:
                continue
            elif a.number > expected:
                # A forward gap is treated as a hard break; another start may
                # yield a better sequence.
                break
        if len(run) > len(best):
            best = run
    return best
