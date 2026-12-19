from __future__ import annotations

import argparse
import json
from pathlib import Path

from sense_ai.domain.math.providers.base import FormulaRecognitionProvider
from sense_ai.domain.math.providers.paddle import PaddleFormulaNetProvider
from sense_ai.domain.math.providers.unimernet import UniMERNetProvider


def load_provider(name: str, cfg: str | None) -> FormulaRecognitionProvider:
    if name == "paddle":
        return PaddleFormulaNetProvider()
    if name == "unimernet":
        if not cfg:
            raise SystemExit("--unimernet-config is required for UniMERNet")
        return UniMERNetProvider(cfg)
    raise SystemExit(f"Unknown provider: {name}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--provider", choices=["paddle", "unimernet"], required=True)
    ap.add_argument("--unimernet-config")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    provider = load_provider(args.provider, args.unimernet_config)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    results = []
    for item in manifest:
        obs = provider.recognize(Path(item["image"]))
        results.append({**item, "observation": obs.to_dict()})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(results)} observations to {args.out}")


if __name__ == "__main__":
    main()
