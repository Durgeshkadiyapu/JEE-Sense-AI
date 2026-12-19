"""Extraction package public API.

The public function is imported lazily to keep evidence/math submodules free of
circular-import side effects.
"""

from typing import Any


def extract_document(*args: Any, **kwargs: Any) -> Any:
    from .pipeline import extract_document as _extract_document

    return _extract_document(*args, **kwargs)


__all__ = ["extract_document"]
