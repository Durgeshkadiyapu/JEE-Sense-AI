from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class FormulaObservation:
    provider: str
    model: str
    source_image: str
    latex: str | None
    confidence: float | None
    status: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "source_image": self.source_image,
            "latex": self.latex,
            "confidence": self.confidence,
            "status": self.status,
            "metadata": self.metadata,
        }


class FormulaRecognitionProvider(Protocol):
    name: str
    model: str

    def recognize(self, image_path: Path) -> FormulaObservation:
        ...
