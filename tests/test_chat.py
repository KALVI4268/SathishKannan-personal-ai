from app.main import choose_chat_model, is_repeating_sequence


def test_choose_chat_model_auto_fallback():
    installed = {"qwen2.5:0.5b", "smollm2:360m"}
    assert choose_chat_model(None, "qwen2.5:1.5b", installed) == "qwen2.5:0.5b"
    assert choose_chat_model(None, "qwen2.5:0.5b", installed) == "qwen2.5:0.5b"
    assert choose_chat_model("smollm2:360m", "qwen2.5:0.5b", installed) == "smollm2:360m"
    assert choose_chat_model(None, "missing", set()) == "missing"


def test_is_repeating_sequence_detects_loop():
    assert is_repeating_sequence(["அ", "ஆ", "இ"] * 3) is True
    assert is_repeating_sequence(["hello", "world", "this", "is", "fine"]) is False
    assert is_repeating_sequence(["a", "b"]) is False
