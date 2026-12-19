from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class SourceCharacter:
    char: str
    x0: float
    y0: float
    x1: float
    y1: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SourceLine:
    page: int
    block_no: int
    line_no: int
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    native_index: int
    characters: tuple[SourceCharacter, ...] = ()
    type3_char_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QuestionAnchor:
    number: int
    page: int
    line_index: int
    x0: float
    y0: float
    x1: float
    y1: float
    text: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QuestionSpan:
    number: int
    start_page: int
    end_page: int
    lines: tuple[SourceLine, ...]
    anchor: QuestionAnchor

    def to_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "start_page": self.start_page,
            "end_page": self.end_page,
            "anchor": self.anchor.to_dict(),
            "lines": [x.to_dict() for x in self.lines],
        }
