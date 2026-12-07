import pytest

@pytest.fixture(autouse=True)
def isolate_local_ai(monkeypatch):
    for key in ('OLLAMA_URL','QDRANT_URL','LLM_API_URL','LLM_API_KEY','LLM_MODEL'):
        monkeypatch.delenv(key,raising=False)
