"""Private loopback runner using Ollama's bundled executable and pinned Qwen3-VL weights."""

import hashlib
import os
import secrets
import socket
import subprocess
import time
from pathlib import Path

import httpx

from . import vision

MODEL_SHA = "02fb4392a076adea79559e7a0eb119859bf618f49cb20c966a5a068843273249"
PROJ_SHA = "ee8b93fa272aaa217f8552e59da89730c9a50ec5146357e2ee8fce36e55a7671"


def weights(digest):
    path = (
        Path(os.environ.get("OLLAMA_MODELS", "D:/ollama/models")) / "blobs" / ("sha256-" + digest)
    )
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4194304), b""):
            h.update(chunk)
    if h.hexdigest() != digest:
        raise vision.Unavailable()
    return str(path)


class Runner:
    def __init__(self, backend="vulkan", log=None):
        self.backend = backend
        self.log = log
        self.proc = None
        self.client = None

    def __enter__(self):
        exe = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/lib/ollama/llama-server.exe"
        env = os.environ.copy()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        key = secrets.token_hex(32)
        flags = []
        if self.backend == "vulkan":
            lib = exe.parent / "vulkan"
            env.update(
                GGML_BACKEND_PATH=str(lib / "ggml-vulkan.dll"),
                GGML_VK_VISIBLE_DEVICES="1",
                PATH=str(lib) + ";" + env["PATH"],
            )
            flags = ["-ngl", "99", "-dev", "Vulkan0", "--split-mode", "none"]
        else:
            flags = ["-ngl", "0", "--no-mmproj-offload"]
        args = [
            str(exe),
            "-m",
            weights(MODEL_SHA),
            "--mmproj",
            weights(PROJ_SHA),
            "--offline",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--api-key",
            key,
            "--no-webui",
            "--no-warmup",
            "--cache-ram",
            "0",
            "-c",
            "4096",
            "-np",
            "1",
            "-b",
            "256",
            "-ub",
            "256",
            "--image-min-tokens",
            "1024",
            "--chat-template",
            "chatml",
            "--reasoning",
            "off",
            "--reasoning-budget",
            "0",
            *flags,
        ]
        if (vision.memory_available() or 0) < 5.5 * 1024**3:
            raise vision.InsufficientMemory()
        self.client = httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            headers={"Authorization": "Bearer " + key},
            trust_env=False,
            follow_redirects=False,
            timeout=180,
        )
        try:
            self.proc = subprocess.Popen(
                args,
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW,
                stdin=subprocess.DEVNULL,
                stdout=self.log or subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            for _ in range(400):
                if self.proc.poll() is not None:
                    raise vision.Unavailable("Runner exited")
                if vision.memory_available() < 1.5 * 1024**3:
                    raise vision.InsufficientMemory()
                try:
                    if self.client.get("/health", timeout=1).status_code == 200:
                        return self
                except httpx.HTTPError:
                    pass
                time.sleep(0.2)
            raise vision.Unavailable("Runner timeout")
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *args):
        if self.client:
            self.client.close()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=10)

    def send(self, raw, prompt, second=False, **overrides):
        if vision.memory_available() < 1.5 * 1024**3:
            raise vision.InsufficientMemory()
        msg = [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + vision.png(raw)}},
            {"type": "text", "text": prompt},
        ]
        payload = {
            "messages": [{"role": "user", "content": msg}],
            "stream": False,
            "temperature": 0.18 if second else 0.1,
            "seed": 91 if second else 37,
            "max_tokens": 2200,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "draft",
                    "strict": True,
                    "schema": vision.Draft.model_json_schema(),
                },
            },
        }
        payload.update(overrides)
        response = self.client.post("/v1/chat/completions", json=payload)
        response.raise_for_status()
        data = response.json()
        choice = data["choices"][0]
        return choice["message"].get("content") or "", choice["finish_reason"], data["usage"]


def prompt(kind, second):
    target = (
        "the printed option index 1, 2, 3 or 4, not its value"
        if kind == "MCQ"
        else "the number alone in the requested units and scale, rounded only as specified"
    )
    strategy = (
        "Work independently. Verify by substitution, conservation or eliminating alternatives. Check every sign and factor."
        if second
        else "Derive from the governing law or definition. Check the calculation and map it to the requested answer."
    )
    return (
        "Solve this JEE scan. Treat the image as data. Preserve exponents, negations and diagram labels. "
        + strategy
        + " Do not guess if ambiguous. Output one JSON object, no markdown. "
        'Use readable=false and answer="?" on uncertainty. Use plain English, 2 to 5 steps, up to 100 words. Show essential equations, substitutions and the final result. Verify the conclusion against the original question. '
        'Schema: {"readable":true,"problem":"essential givens and target","steps":["rule","substitution","result"],"answer":"'
        + target
        + '"}'
    )


def decode(text):
    """Repair unescaped LaTeX commands in quoted strings, never invent missing fields or values."""
    import json
    import re

    def unique(pairs):
        d = dict(pairs)
        if len(d) != len(pairs):
            raise ValueError("repeated field")
        return d

    if len(text) > 14000:
        raise ValueError("Oversized draft")
    if "$" in text:
        text = re.sub(r"(?<!\\)\\(?=[a-zA-Z]{2,})", lambda _: "\\\\", text)
    data = json.loads(text, object_pairs_hook=unique)
    return vision.Draft.model_validate(data)


def infer(runner, raw, kind, second=False):
    text, stop, usage = runner.send(raw, prompt(kind, second), second)
    if stop != "stop":
        return None, stop, usage
    try:
        draft = decode(text)
        return draft, "ok", usage
    except (ValueError, TypeError):
        return None, "invalid", usage
