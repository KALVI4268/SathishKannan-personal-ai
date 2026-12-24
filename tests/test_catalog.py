from app.catalog import MODEL_CATALOG, MODEL_IDS, get_model, recommend_context_length, recommend_model


def test_eight_gb_recommendation():
    assert recommend_model(8) == "qwen2.5:0.5b"
    assert recommend_context_length(8) == 2048


def test_recommendation_tiers():
    assert recommend_model(4) == "smollm2:360m"
    assert recommend_model(8) == "qwen2.5:0.5b"
    assert recommend_model(14) == "qwen2.5:1.5b"
    assert recommend_model(16) == "qwen2.5:3b"
    assert recommend_context_length(4) == 1024
    assert recommend_context_length(16) == 4096


def test_catalog_is_unique_and_tracked():
    ids = [model["id"] for model in MODEL_CATALOG]
    assert len(ids) == len(set(ids))
    assert set(ids) == MODEL_IDS
    assert get_model("qwen2.5:0.5b")["license"] == "Apache-2.0"
    assert get_model("unknown") is None
