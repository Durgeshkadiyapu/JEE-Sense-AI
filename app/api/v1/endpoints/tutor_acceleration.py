"""Bounded, single-worker local Qwen inference and content checks."""

import atexit
import contextlib
import hashlib
import os
import threading
from pathlib import Path

import httpx

from . import arithmetic, vision, vision_runner

IDLE_SECONDS = 90
_LOCK = threading.Lock()
_worker = None
_expiry = None
_epoch = 0


def enabled():
    return os.environ.get("JEE_TUTOR_ENGINE", "ollama") == "local-vulkan"


def digest():
    code = Path(vision_runner.__file__).read_bytes()
    return (
        "local-vulkan:"
        + hashlib.sha256(
            code + vision_runner.MODEL_SHA.encode() + vision_runner.PROJ_SHA.encode()
        ).hexdigest()
    )


def _release():
    global _worker, _expiry
    if _expiry:
        _expiry.cancel()
        _expiry = None
    if _worker:
        worker, _worker = _worker, None
        worker.__exit__()


def close(epoch=None):
    with _LOCK:
        if epoch is None or epoch == _epoch:
            _release()


@contextlib.contextmanager
def session():
    """Never evict a runner while one question is being processed."""
    global _worker, _expiry, _epoch
    with _LOCK:
        _epoch += 1
        if _expiry:
            _expiry.cancel()
        try:
            if _worker and _worker.proc.poll() is not None:
                _release()
            if _worker is None:
                _worker = vision_runner.Runner().__enter__()
            yield _worker
        except vision.BadDraft:
            raise
        except (httpx.HTTPError, OSError, KeyError, ValueError, TypeError) as exc:
            _release()
            raise vision.Unavailable() from exc
        except BaseException:
            _release()
            raise
        finally:
            if _worker:
                _expiry = threading.Timer(IDLE_SECONDS, close, args=(_epoch,))
                _expiry.daemon = True
                _expiry.start()


def infer(worker, raw, kind, second):
    draft, status, _ = vision_runner.infer(worker, raw, kind, second)
    if status != "ok" or draft is None:
        raise vision.BadDraft()
    return draft


def first_blocker(row, draft, equivalent):
    """Only short-circuit if no possible second draft could pass the original gate."""
    if not draft.readable:
        return "unclear_image"
    if not equivalent(row["type"], draft.answer, draft.answer):
        return "model_disagreement"
    if not equivalent(row["type"], draft.answer, row["printed_answer"]):
        return "key_disagreement"
    if arithmetic.inspect_steps(draft.steps)["conflicting_steps"]:
        return "arithmetic_conflict"
    return None


atexit.register(close)
