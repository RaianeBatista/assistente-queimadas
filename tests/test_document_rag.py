from src.document_rag import chunk_text, create_embeddings, extract_section_context


class FakeResponse:
    status_code = 200

    def json(self):
        return {"embeddings": [[0.1] * 768, [0.2] * 768]}


def test_chunk_text_keeps_word_overlap_between_adjacent_chunks():
    chunks = chunk_text("one two three four five", max_chars=12, overlap_chars=4)

    assert chunks == ["one two", "two three", "three four", "four five"]


def test_chunk_text_rejects_overlap_equal_to_chunk_size():
    try:
        chunk_text("some words", max_chars=10, overlap_chars=10)
    except ValueError as exc:
        assert "overlap_chars" in str(exc)
    else:
        raise AssertionError("Expected invalid chunk overlap to raise ValueError")


def test_extract_section_context_preserves_fire_biome_heading():
    text = "Dados anteriores. EVENTOS DE FOGO: PANTANAL 03 de Setembro 2024"

    assert extract_section_context(text) == "EVENTOS DE FOGO: PANTANAL"


def test_create_embeddings_uses_ollama_batch_endpoint(monkeypatch):
    request = {}

    def fake_post(url, json, timeout):
        request.update({"url": url, "json": json, "timeout": timeout})
        return FakeResponse()

    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.test/")
    monkeypatch.setenv("OLLAMA_EMBEDDING_MODEL", "embeddinggemma")
    monkeypatch.setattr("src.document_rag.requests.post", fake_post)

    embeddings = create_embeddings(["trecho 1", "trecho 2"])

    assert request["url"] == "http://ollama.test/api/embed"
    assert request["json"] == {
        "model": "embeddinggemma",
        "input": ["trecho 1", "trecho 2"],
    }
    assert len(embeddings) == 2
    assert len(embeddings[0]) == 768
