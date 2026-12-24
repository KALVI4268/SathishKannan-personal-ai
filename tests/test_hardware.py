from app.catalog import MODEL_IDS
from app.hardware import detect_hardware


def test_detect_hardware_returns_safe_recommendation(tmp_path):
    data_dir = tmp_path / "data"
    info = detect_hardware(data_dir)
    assert data_dir.exists()
    assert info["ram_total_gb"] > 0
    assert info["ram_available_gb"] >= 0
    assert info["cpu_count"] >= 1
    assert info["disk_free_gb"] >= 0
    assert info["recommended_model"] in MODEL_IDS
    assert info["recommended_context_length"] in {1024, 2048, 4096}
    assert isinstance(info["gpus"], list)
