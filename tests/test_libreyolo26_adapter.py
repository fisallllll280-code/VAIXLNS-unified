import hashlib
import json
from pathlib import Path
import pytest
from vision.libreyolo26_adapter import ALLOWED_MODELS, LibreYOLO26Adapter

class FakeModel:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
    def __call__(self, image, save=False):
        return {"image": image, "save": save, "detections": [{"class_id": 1}]}

def fixture(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "weights").mkdir()
    (tmp_path / "images" / "sample.jpg").write_bytes(b"fake-image-bytes")
    checkpoint = tmp_path / "weights" / "LibreYOLO26n.pt"
    checkpoint.write_bytes(b"fake-checkpoint-bytes")
    return hashlib.sha256(checkpoint.read_bytes()).hexdigest()

def test_registry_has_all_25_variants():
    assert len(ALLOWED_MODELS) == 25
    assert {"LibreYOLO26n", "LibreYOLO26xl-seg", "LibreYOLO26m-pose", "LibreYOLO26s-obb", "LibreYOLO26l-cls"} <= ALLOWED_MODELS

def test_local_inference_is_noncanonical(tmp_path):
    digest = fixture(tmp_path)
    adapter = LibreYOLO26Adapter(tmp_path, model_factory=FakeModel)
    result = adapter.predict(model_id="LibreYOLO26n", image_path="images/sample.jpg", checkpoint_path="weights/LibreYOLO26n.pt", expected_checkpoint_sha256=digest)
    assert result.task == "detection"
    assert result.result["save"] is False
    assert result.checkpoint_sha256 == digest
    assert result.canonical is False
    assert result.execution_permitted is False
    assert result.trust == "untrusted_model_observation"

def test_rejects_unlisted_model(tmp_path):
    digest = fixture(tmp_path)
    adapter = LibreYOLO26Adapter(tmp_path, model_factory=FakeModel)
    with pytest.raises(ValueError, match="VISION_MODEL_NOT_ALLOWLISTED"):
        adapter.predict(model_id="YOLO26x", image_path="images/sample.jpg", checkpoint_path="weights/LibreYOLO26n.pt", expected_checkpoint_sha256=digest)

def test_rejects_checkpoint_digest_mismatch(tmp_path):
    fixture(tmp_path)
    adapter = LibreYOLO26Adapter(tmp_path, model_factory=FakeModel)
    with pytest.raises(ValueError, match="VISION_CHECKPOINT_DIGEST_MISMATCH"):
        adapter.predict(model_id="LibreYOLO26n", image_path="images/sample.jpg", checkpoint_path="weights/LibreYOLO26n.pt", expected_checkpoint_sha256="0" * 64)

def test_blocks_parent_absolute_and_symlink_paths(tmp_path):
    digest = fixture(tmp_path)
    adapter = LibreYOLO26Adapter(tmp_path, model_factory=FakeModel)
    common = dict(model_id="LibreYOLO26n", checkpoint_path="weights/LibreYOLO26n.pt", expected_checkpoint_sha256=digest)
    with pytest.raises(ValueError, match="VISION_PATH_MUST_BE_RELATIVE"):
        adapter.predict(**common, image_path="../outside.jpg")
    with pytest.raises(ValueError, match="VISION_PATH_MUST_BE_RELATIVE"):
        adapter.predict(**common, image_path=str(tmp_path / "images/sample.jpg"))
    outside = tmp_path.parent / "outside.jpg"
    outside.write_bytes(b"outside")
    (tmp_path / "images" / "link.jpg").symlink_to(outside)
    with pytest.raises(ValueError, match="VISION_SYMLINK_PATH_BLOCKED"):
        adapter.predict(**common, image_path="images/link.jpg")

def test_registry_license_and_governance():
    data = json.loads(Path("config/vision_models.registry.json").read_text())
    assert data["provider"]["code_license"] == "Apache-2.0"
    assert data["provider"]["weights_license"].startswith("Apache-2.0")
    assert data["runtime"]["implicit_downloads"] is False
    assert data["governance"]["default_enabled"] is False
