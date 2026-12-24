MODEL_CATALOG = (
    {
        "id": "smollm2:360m",
        "name": "SmolLM2 360M",
        "parameters_b": 0.36,
        "license": "Apache-2.0",
        "languages": ["English"],
        "description": "Smallest option for very limited memory; English only.",
    },
    {
        "id": "qwen2.5:0.5b",
        "name": "Qwen 2.5 0.5B",
        "parameters_b": 0.5,
        "license": "Apache-2.0",
        "languages": ["English", "Hindi", "Tamil with limited quality"],
        "description": "Recommended starting point for an 8 GB RAM CPU-only computer.",
    },
    {
        "id": "qwen2.5:1.5b",
        "name": "Qwen 2.5 1.5B",
        "parameters_b": 1.5,
        "license": "Apache-2.0",
        "languages": ["English", "Hindi", "Tamil with limited quality"],
        "description": "Better quality with higher RAM and CPU requirements.",
    },
    {
        "id": "qwen2.5:3b",
        "name": "Qwen 2.5 3B",
        "parameters_b": 3.0,
        "license": "Apache-2.0",
        "languages": ["English", "Hindi", "Tamil with limited quality"],
        "description": "Larger option for computers with at least 16 GB RAM.",
    },
)

MODEL_IDS = frozenset(model["id"] for model in MODEL_CATALOG)


def get_model(model_id: str) -> dict | None:
    return next((model for model in MODEL_CATALOG if model["id"] == model_id), None)


def recommend_model(ram_gb: float) -> str:
    if ram_gb < 6:
        return "smollm2:360m"
    if ram_gb < 12:
        return "qwen2.5:0.5b"
    if ram_gb < 16:
        return "qwen2.5:1.5b"
    return "qwen2.5:3b"


def recommend_context_length(ram_gb: float) -> int:
    if ram_gb < 6:
        return 1024
    if ram_gb < 16:
        return 2048
    return 4096
