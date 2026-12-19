from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import FormulaObservation


class PaddleFormulaNetProvider:
    """Optional adapter for PaddleOCR FormulaRecognition.

    The core Sense AI environment does not import PaddleOCR. Install it in a
    dedicated provider environment and instantiate this adapter there.
    """

    name = "paddleocr"

    def __init__(self, model_name: str = "PP-FormulaNet_plus-L") -> None:
        self.model = model_name
        try:
            from paddleocr import FormulaRecognition  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "PaddleOCR is not installed. Install the provider environment separately."
            ) from exc
        self._model = FormulaRecognition(model_name=model_name)

    def recognize(self, image_path: Path) -> FormulaObservation:
        try:
            result = next(iter(self._model.predict(input=str(image_path), batch_size=1)))
            payload: dict[str, Any] = getattr(result, "json", lambda: {})()
            if not payload and hasattr(result, "res"):
                payload = {"res": result.res}
            res = payload.get("res", payload) if isinstance(payload, dict) else {}
            latex = res.get("rec_formula") if isinstance(res, dict) else None
            score = res.get("rec_score") if isinstance(res, dict) else None
            return FormulaObservation(
                provider=self.name,
                model=self.model,
                source_image=str(image_path),
                latex=latex,
                confidence=float(score) if isinstance(score, (int, float)) else None,
                status="OK" if latex else "EMPTY",
                metadata={"raw_keys": sorted(res.keys()) if isinstance(res, dict) else []},
            )
        except Exception as exc:
            return FormulaObservation(
                provider=self.name,
                model=self.model,
                source_image=str(image_path),
                latex=None,
                confidence=None,
                status="ERROR",
                metadata={"error": type(exc).__name__, "message": str(exc)},
            )
