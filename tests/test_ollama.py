from app import ollama


def test_default_ollama_url(monkeypatch):
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    assert ollama.get_base_url() == "http://127.0.0.1:11434"


def test_ollama_url_is_trimmed(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:11434/")
    assert ollama.get_base_url() == "http://127.0.0.1:11434"
