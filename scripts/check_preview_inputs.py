"""Rehearse a minimal preview from the audited inputs and a fresh Vite build.

This checks the current restricted inclusion patterns with Python pathlib.
The Docker build in CI remains authoritative for Docker's ignore semantics.
"""

import argparse
import hashlib
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "app/preview.Dockerfile.dockerignore"
# The homepage guide is the only reviewed PDF. Keep source papers out of the image.
PUBLIC_GUIDE = Path("frontend/public/assets/home/jee-sense-ai-guide.pdf")
GUIDE_SHA256 = "b80e16c7ce645ad5dcb4bedec4cb89d4242930c1052c72d587bf8af3de0b8bc6"
GLOBS = {
    "app/original525/*.png",
    "frontend/src/**/*.ts",
    "frontend/src/**/*.tsx",
    "frontend/src/**/*.css",
    "frontend/src/*.svg",
}
EMPTY_MAPS = ("revision_items", "solution_checks", "question_guides", "tutor_exclusions")
PUBLIC_DATA = {
    "scripts/syllabus_seed.json",
    "frontend/package.json",
    "app/original_neighbors.json",
    "app/original525/scores.json",
    "app/original525/search.json",
    "app/original525/importance.json",
    "app/original525/manifest.json",
    "frontend/tsconfig.json",
    "app/api/v1/endpoints/importance_snapshot.json",
    "app/api/v1/endpoints/study_strategies.json",
}


def sources():
    rules = [
        line.strip()
        for line in RULES.read_text("utf8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    if rules[0] != "**":
        raise ValueError("Start with a closed build context")
    allowed = set()
    for line in rules[1:]:
        if not line.startswith("!"):
            continue
        name = line[1:]
        if name not in GLOBS and any(w in name for w in "*?[]"):
            raise ValueError("Unexpected preview input pattern")
        if not name.startswith(("app/", "frontend/")) and name != "scripts/syllabus_seed.json":
            raise ValueError("Unexpected preview input")
        if any(p.startswith(".") for p in Path(name).parts):
            raise ValueError("Unexpected preview input")
        matches = list(ROOT.glob(name))
        if not matches:
            raise ValueError(f"No files match {name}")
        for file in matches:
            relative = file.relative_to(ROOT)
            if (
                not file.is_file()
                or file.is_symlink()
                or not file.resolve().is_relative_to(ROOT)
                or any(p.startswith(".") for p in relative.parts)
                or file.name.startswith("prepwiser_")
                or (file.suffix.lower() == ".json" and relative.as_posix() not in PUBLIC_DATA)
                or (
                    file.suffix.lower() == ".pdf"
                    and (
                        relative != PUBLIC_GUIDE
                        or hashlib.sha256(file.read_bytes()).hexdigest() != GUIDE_SHA256
                    )
                )
                or file.suffix.lower()
                in {
                    ".jsonl",
                    ".sqlite",
                    ".sqlite3",
                    ".db",
                    ".key",
                    ".pem",
                    ".npz",
                    ".onnx",
                    ".csv",
                    ".zip",
                }
            ):
                raise ValueError(f"Unsafe build input in {name}")
            allowed.add(relative)
    for folder in ("frontend/src", "frontend/public"):
        required = {f.relative_to(ROOT) for f in (ROOT / folder).rglob("*") if f.is_file()}
        if required - allowed:
            raise ValueError(f"Unlisted {folder} inputs. Review before releasing.")
    return allowed


def rehearse(dist):
    allowed = sources()
    print(len(allowed), "preview source files checked", flush=True)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for relative in allowed:
            if relative.parts[0] == "frontend" and relative.name != "DMSans_400Regular.ttf":
                continue
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        for name in EMPTY_MAPS:
            target = root / "app/api/v1/endpoints" / (name + ".json")
            if target.exists():
                raise ValueError("Private question metadata in build inputs")
            target.write_text("{}\n", encoding="utf8")
        shutil.copytree(dist, root / "frontend/dist")
        env = {
            k: os.environ[k]
            for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG")
            if k in os.environ
        }
        env.update(
            DATABASE_URL="postgresql+asyncpg://dummy:dummy@127.0.0.1:1/unused",
            SECRET_KEY=secrets.token_hex(32),
            RENDER_GIT_COMMIT="0" * 40,
        )
        # Use only the staging directory for app imports. No local .env, provider or DB.
        script = (ROOT / "scripts/preview_smoke.py").read_text("utf8")
        bootstrap = """import sys, os
sys.path.insert(0, os.getcwd())
for package in ('numpy', 'onnxruntime', 'tokenizers', 'sqlalchemy', 'asyncpg'):
    sys.modules[package] = None
def offline(event, args):
    # On Windows asyncio wakes the event loop with a loopback socket pair.
    if event == 'socket.connect' and args[1][0] in ('127.0.0.1', '::1'):
        return
    if event in ('socket.connect', 'socket.getaddrinfo'):
        raise RuntimeError('Network unavailable during preview rehearsal')
sys.addaudithook(offline)
"""
        subprocess.run(
            [sys.executable, "-I", "-B", "-"],
            cwd=root,
            env=env,
            input=(bootstrap + script).encode("utf8"),
            check=True,
            timeout=120,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "dist", type=Path, nargs="?", help="Directory containing a fresh frontend build"
    )
    parser.add_argument("--inputs-only", action="store_true", help="Audit sources before building")
    args = parser.parse_args()
    if args.inputs_only:
        print(len(sources()), "preview source files checked")
    elif args.dist:
        rehearse(args.dist.resolve(strict=True))
    else:
        parser.error("Supply a build directory or use --inputs-only")
