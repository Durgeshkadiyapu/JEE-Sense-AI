from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from .base import FormulaObservation


class UniMERNetProvider:
    """Optional adapter following the official UniMERNet inference pattern.

    UniMERNet is intentionally isolated from the core extraction environment.
    Its upstream package currently brings a larger ML dependency stack.
    """

    name = "unimernet"

    def __init__(self, cfg_path: str | Path, model_name: str = "unimernet") -> None:
        self.model = model_name
        self.cfg_path = Path(cfg_path)
        if not self.cfg_path.exists():
            raise FileNotFoundError(self.cfg_path)
        try:
            self._tasks = importlib.import_module("unimernet.tasks")
            config_mod = importlib.import_module("unimernet.common.config")
            self._load_processor = importlib.import_module("unimernet.processors").load_processor
            self._Config = config_mod.Config
        except ImportError as exc:
            raise RuntimeError(
                "UniMERNet is not installed. Install the provider environment separately."
            ) from exc

        import argparse
        import torch

        args = argparse.Namespace(cfg_path=str(self.cfg_path), options=None)
        cfg = self._Config(args)
        task = self._tasks.setup_task(cfg)
        self._model = task.build_model(cfg)
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._model.to(self._device)
        self._model.eval()
        self._processor = self._load_processor(
            "formula_image_eval", cfg.config.datasets.formula_rec_eval.vis_processor.eval
        )

    def recognize(self, image_path: Path) -> FormulaObservation:
        try:
            from PIL import Image
            import torch

            image = Image.open(image_path).convert("RGB")
            tensor = self._processor(image).unsqueeze(0).to(self._device)
            with torch.no_grad():
                output: dict[str, Any] = self._model.generate({"image": tensor})
            latex = str(output["pred_str"][0]) if output.get("pred_str") else None
            return FormulaObservation(
                provider=self.name,
                model=self.model,
                source_image=str(image_path),
                latex=latex,
                confidence=None,
                status="OK" if latex else "EMPTY",
                metadata={},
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
