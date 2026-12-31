"""Governed local-checkpoint adapter for LibreYOLO26; no implicit downloads."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import Any, Callable

TASK_SUFFIXES = {"detection": "", "segmentation": "-seg", "pose": "-pose", "obb": "-obb", "classification": "-cls"}
SIZES = ("n", "s", "m", "l", "xl")
ALLOWED_MODELS = frozenset(f"LibreYOLO26{size}{suffix}" for size in SIZES for suffix in TASK_SUFFIXES.values())
MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_CHECKPOINT_BYTES = 2 * 1024 * 1024 * 1024

@dataclass(frozen=True)
class VisionObservation:
    model_id: str
    task: str
    image_path: str
    image_sha256: str
    checkpoint_path: str
    checkpoint_sha256: str
    result: Any
    authority: str = "VAIXLNS"
    trust: str = "untrusted_model_observation"
    canonical: bool = False
    execution_permitted: bool = False

def _sha256_file(path: Path, max_bytes: int) -> str:
    size = path.stat().st_size
    if size <= 0 or size > max_bytes:
        raise ValueError("VISION_FILE_SIZE_OUT_OF_RANGE")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _confined_file(root: Path, relative_path: str) -> Path:
    candidate_path = Path(relative_path)
    if not relative_path or candidate_path.is_absolute() or ".." in candidate_path.parts:
        raise ValueError("VISION_PATH_MUST_BE_RELATIVE_AND_CONFINED")
    current = root
    for part in candidate_path.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("VISION_SYMLINK_PATH_BLOCKED")
    try:
        resolved = (root / candidate_path).resolve(strict=True)
    except OSError:
        raise FileNotFoundError(relative_path) from None
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError("VISION_PATH_OUTSIDE_WORKSPACE")
    return resolved

class LibreYOLO26Adapter:
    """Load a verified local checkpoint and produce non-canonical observations."""
    def __init__(self, workspace_root: str | Path, model_factory: Callable[[str], Any] | None = None):
        self.root = Path(workspace_root).resolve()
        self._model_factory = model_factory

    def _factory(self):
        if self._model_factory is not None:
            return self._model_factory
        try:
            from libreyolo import LibreYOLO
        except ImportError as exc:
            raise RuntimeError("LIBREYOLO_NOT_INSTALLED: install the optional dependency in an isolated environment.") from exc
        self._model_factory = LibreYOLO
        return self._model_factory

    def predict(self, *, model_id: str, image_path: str, checkpoint_path: str, expected_checkpoint_sha256: str) -> VisionObservation:
        if model_id not in ALLOWED_MODELS:
            raise ValueError("VISION_MODEL_NOT_ALLOWLISTED")
        if not isinstance(expected_checkpoint_sha256, str) or len(expected_checkpoint_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_checkpoint_sha256):
            raise ValueError("VISION_CHECKPOINT_SHA256_REQUIRED")
        image = _confined_file(self.root, image_path)
        checkpoint = _confined_file(self.root, checkpoint_path)
        image_hash = _sha256_file(image, MAX_IMAGE_BYTES)
        checkpoint_hash = _sha256_file(checkpoint, MAX_CHECKPOINT_BYTES)
        if checkpoint_hash != expected_checkpoint_sha256:
            raise ValueError("VISION_CHECKPOINT_DIGEST_MISMATCH")
        model = self._factory()(str(checkpoint))
        result = model(str(image), save=False)
        suffix = model_id.removeprefix("LibreYOLO26")
        task = next(name for name, marker in TASK_SUFFIXES.items() if marker == suffix[len(suffix.rstrip("nslx")):] if False) if False else None
        size = next((item for item in SIZES if suffix.startswith(item)), None)
        if size is None:
            raise ValueError("VISION_MODEL_ID_INVALID")
        marker = suffix[len(size):]
        task = next((name for name, value in TASK_SUFFIXES.items() if value == marker), None)
        if task is None:
            raise ValueError("VISION_MODEL_TASK_INVALID")
        return VisionObservation(
            model_id=model_id, task=task,
            image_path=image.relative_to(self.root).as_posix(), image_sha256=image_hash,
            checkpoint_path=checkpoint.relative_to(self.root).as_posix(), checkpoint_sha256=checkpoint_hash,
            result=result,
        )
