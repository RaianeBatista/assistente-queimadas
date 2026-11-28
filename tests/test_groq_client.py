import pytest

from src.groq_client import answer_with_groq


class FakeResponse:
    status_code = 200

    def json(self):
        return {"choices": [{"message": {"content": "Resposta [S1]."}}]}


def test_answer_with_groq_sends_retrieved_source_context(monkeypatch):
    request = {}

    def fake_post(url, headers, json, timeout):
        request.update(
            {"url": url, "headers": headers, "json": json, "timeout": timeout}
        )
        return FakeResponse()

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "test-model")
    monkeypatch.setattr("src.groq_client.requests.post", fake_post)

    answer, sources = answer_with_groq(
        "O que diz o relatório?",
        [
            {
                "source_file": "boletim.pdf",
                "page_number": 4,
                "content": "Texto encontrado no boletim.",
            }
        ],
    )

    assert answer == "Resposta [S1]."
    assert sources == [
        {"label": "S1", "source_file": "boletim.pdf", "page_number": 4}
    ]
    assert request["headers"]["Authorization"] == "Bearer test-key"
    assert "[S1] Documento: boletim.pdf; página: 4" in request["json"]["messages"][1]["content"]


def test_answer_with_groq_surfaces_provider_rate_limit_detail(monkeypatch):
    class RateLimitResponse:
        status_code = 429

        def json(self):
            return {"error": {"message": "request limit reached"}}

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        "src.groq_client.requests.post",
        lambda *_args, **_kwargs: RateLimitResponse(),
    )

    with pytest.raises(RuntimeError, match="HTTP 429.*request limit reached"):
        answer_with_groq(
            "Pergunta",
            [{"source_file": "boletim.pdf", "page_number": 1, "content": "Texto"}],
        )
