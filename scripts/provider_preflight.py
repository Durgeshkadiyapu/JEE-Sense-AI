from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
from pathlib import Path


def check(name: str) -> dict[str, object]:
    return {"name": name, "installed": importlib.util.find_spec(name) is not None}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["unimernet", "paddle"], required=True)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    result = {
        "python": sys.version,
        "python_major_minor": f"{sys.version_info.major}.{sys.version_info.minor}",
        "platform": platform.platform(),
        "provider": args.provider,
        "python_ok": sys.version_info[:2] == (3, 10),
        "packages": {},
    }
    modules = ["unimernet", "torch", "PIL"] if args.provider == "unimernet" else ["paddleocr", "paddle"]
    result["packages"] = {m: check(m) for m in modules}
    result["ready"] = bool(result["python_ok"]) and all(v["installed"] for v in result["packages"].values())
    text = json.dumps(result, indent=2)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
