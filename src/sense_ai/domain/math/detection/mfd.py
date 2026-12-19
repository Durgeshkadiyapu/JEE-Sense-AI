from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Protocol

import fitz


@dataclass(frozen=True)
class DetectionBox:
    page: int
    bbox: tuple[float, float, float, float]
    confidence: float | None
    label: str = "formula"
    source: str = "mfd"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "bbox": list(self.bbox),
            "confidence": self.confidence,
            "label": self.label,
            "source": self.source,
            "metadata": self.metadata,
        }


class FormulaDetectionProvider(Protocol):
    name: str
    model: str

    def detect_page(self, page_image: Path, page_number: int, page_rect: tuple[float, float, float, float], scale: float) -> list[DetectionBox]:
        ...


class PDFExtractKitMFDProvider:
    """Optional adapter for the official PDF-Extract-Kit MFD YOLO weights.

    Upstream UniMERNet documents this model as `MFD/weights.pt` and runs it
    with Ultralytics. The provider is isolated so the core environment does
    not require Ultralytics.
    """

    name = "pdf_extract_kit_mfd"

    def __init__(self, weights: str | Path, *, conf: float = 0.25, iou: float = 0.50, device: str | None = None) -> None:
        self.weights = Path(weights)
        if not self.weights.exists():
            raise FileNotFoundError(self.weights)
        self.model = self.weights.name
        try:
            from ultralytics import YOLO  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("Ultralytics is not installed in the MFD provider environment.") from exc
        self._yolo = YOLO(str(self.weights))
        self.conf = conf
        self.iou = iou
        self.device = device

    def detect_page(self, page_image: Path, page_number: int, page_rect: tuple[float, float, float, float], scale: float) -> list[DetectionBox]:
        try:
            kwargs: dict[str, Any] = {"source": str(page_image), "conf": self.conf, "iou": self.iou, "verbose": False}
            if self.device:
                kwargs["device"] = self.device
            results = self._yolo.predict(**kwargs)
            out: list[DetectionBox] = []
            page_w = float(page_rect[2] - page_rect[0])
            page_h = float(page_rect[3] - page_rect[1])
            for result in results:
                boxes = getattr(result, "boxes", None)
                if boxes is None:
                    continue
                xyxy = getattr(boxes, "xyxy", None)
                confs = getattr(boxes, "conf", None)
                classes = getattr(boxes, "cls", None)
                names = getattr(result, "names", {}) or {}
                if xyxy is None:
                    continue
                xy = xyxy.cpu().tolist() if hasattr(xyxy, "cpu") else xyxy.tolist()
                cc = confs.cpu().tolist() if confs is not None and hasattr(confs, "cpu") else (confs.tolist() if confs is not None else [None] * len(xy))
                cl = classes.cpu().tolist() if classes is not None and hasattr(classes, "cpu") else (classes.tolist() if classes is not None else [None] * len(xy))
                for i, b in enumerate(xy):
                    # Ultralytics coordinates are raster pixels. The rendered
                    # page starts at (0,0), so inverse-scale into PDF points.
                    x0, y0, x1, y1 = (float(v) / scale for v in b)
                    x0 = max(0.0, min(page_w, x0)); x1 = max(0.0, min(page_w, x1))
                    y0 = max(0.0, min(page_h, y0)); y1 = max(0.0, min(page_h, y1))
                    if x1 <= x0 or y1 <= y0:
                        continue
                    cls_id = int(cl[i]) if i < len(cl) and cl[i] is not None else None
                    label = str(names.get(cls_id, "formula")) if isinstance(names, dict) and cls_id is not None else "formula"
                    out.append(DetectionBox(page_number, (x0, y0, x1, y1), float(cc[i]) if i < len(cc) and cc[i] is not None else None, label, self.name, {"class_id": cls_id}))
            return out
        except Exception as exc:
            raise RuntimeError(f"MFD inference failed on page {page_number}: {type(exc).__name__}: {exc}") from exc


def render_page(pdf_path: Path, page_number: int, out: Path, *, scale: float = 2.0) -> tuple[float, float, float, float]:
    with fitz.open(pdf_path) as doc:
        page = doc[page_number - 1]
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        out.parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(out))
        r = page.rect
        return (float(r.x0), float(r.y0), float(r.x1), float(r.y1))


def intersection(a: Iterable[float], b: Iterable[float]) -> float:
    a = tuple(a); b = tuple(b)
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def area(b: Iterable[float]) -> float:
    b = tuple(b)
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def iou(a: Iterable[float], b: Iterable[float]) -> float:
    inter = intersection(a, b)
    union = area(a) + area(b) - inter
    return inter / union if union else 0.0


@dataclass(frozen=True)
class DetectionMatch:
    mfd_index: int
    native_index: int
    iou: float


def match_boxes(mfd: Iterable[DetectionBox], native: Iterable[Any], *, iou_threshold: float = 0.20) -> tuple[DetectionMatch, ...]:
    """Greedy one-to-one spatial matching for shadow comparison.

    This is agreement analysis, not ground-truth evaluation. Native regions
    are a detector hypothesis, so matches must never be treated as accuracy.
    """
    mfd = list(mfd); native = list(native)
    pairs: list[tuple[float, int, int]] = []
    for mi, m in enumerate(mfd):
        for ni, n in enumerate(native):
            score = iou(m.bbox, n.bbox)
            if score >= iou_threshold:
                pairs.append((score, mi, ni))
    pairs.sort(reverse=True)
    used_m: set[int] = set(); used_n: set[int] = set(); out: list[DetectionMatch] = []
    for score, mi, ni in pairs:
        if mi in used_m or ni in used_n:
            continue
        used_m.add(mi); used_n.add(ni)
        out.append(DetectionMatch(mi, ni, score))
    return tuple(out)
