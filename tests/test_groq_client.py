import pytest

from src.groq_client import _format_grounded_claims, answer_with_groq


class FakeResponse:
    status_code = 200

    def json(self):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"claims":[{"text":"Resposta fundamentada.",'
                            '"evidence":[{"source":"S1",'
                            '"quote":"Texto encontrado no boletim."}]}]}'
                        )
                    }
                }
            ]
        }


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

    assert answer == "Resposta fundamentada. [S1]"
    assert sources == [
        {"label": "S1", "source_file": "boletim.pdf", "page_number": 4}
    ]
    assert request["headers"]["Authorization"] == "Bearer test-key"
    assert "[S1] Documento: boletim.pdf; página: 4" in request["json"]["messages"][1]["content"]
    assert '"claims"' in request["json"]["messages"][0]["content"]
    assert request["json"]["response_format"] == {"type": "json_object"}


def test_answer_with_groq_rejects_evidence_not_found_in_source(monkeypatch):
    class UnsupportedEvidenceResponse:
        status_code = 200

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"claims":[{"text":"Resposta.",'
                                '"evidence":[{"source":"S1",'
                                '"quote":"Texto inventado."}]}]}'
                            )
                        }
                    }
                ]
            }

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        "src.groq_client.requests.post",
        lambda *_args, **_kwargs: UnsupportedEvidenceResponse(),
    )

    with pytest.raises(RuntimeError, match="após uma tentativa de correção") as exc:
        answer_with_groq(
            "Pergunta",
            [
                {
                    "source_file": "boletim.pdf",
                    "page_number": 1,
                    "content": "Texto verdadeiro no boletim.",
                }
            ],
        )
    assert "evidência citada em S1" in str(exc.value.__cause__)


def test_answer_with_groq_retries_when_claim_contains_unsupported_number(monkeypatch):
    class ContentResponse:
        status_code = 200

        def __init__(self, content):
            self.content = content

        def json(self):
            return {"choices": [{"message": {"content": self.content}}]}

    responses = iter(
        [
            ContentResponse(
                '{"claims":[{"text":"O total é 3.331.",'
                '"evidence":[{"source":"S1",'
                '"quote":"1.862 eventos, 59 eventos e 1.410 eventos"}]}]}'
            ),
            ContentResponse(
                '{"claims":[{"text":"O total não está explicitamente informado.",'
                '"evidence":[{"source":"S1",'
                '"quote":"1.862 eventos, 59 eventos e 1.410 eventos"}]}]}'
            ),
        ]
    )
    calls = []

    def fake_post(_url, headers, json, timeout):
        calls.append(json)
        return next(responses)

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr("src.groq_client.requests.post", fake_post)

    answer, _sources = answer_with_groq(
        "Qual é o total?",
        [
            {
                "source_file": "boletim.pdf",
                "page_number": 1,
                "content": "1.862 eventos, 59 eventos e 1.410 eventos",
            }
        ],
    )

    assert answer == "O total não está explicitamente informado. [S1]"
    assert len(calls) == 2
    assert calls[1]["messages"][-1]["role"] == "user"


def test_aggregate_claim_must_explain_section_and_paragraph_biomes():
    source_text = (
        "EVENTOS DE FOGO: PANTANAL. "
        "59 eventos de fogo* ativos na Amazônia."
    )
    raw_answer = (
        '{"claims":[{"text":"Há 59 eventos ativos no Pantanal.",'
        '"evidence":[{"source":"S1",'
        '"quote":"EVENTOS DE FOGO: PANTANAL. '
        '59 eventos de fogo* ativos na Amazônia."}]}]}'
    )

    with pytest.raises(RuntimeError, match="atribui 59 eventos ativos a Amazônia"):
        _format_grounded_claims(
            raw_answer,
            {"S1": source_text},
            "Qual é o total combinado de eventos ativos?",
        )


def test_aggregate_claim_can_state_a_section_and_paragraph_mismatch():
    source_text = (
        "EVENTOS DE FOGO: PANTANAL. "
        "59 eventos de fogo* ativos na Amazônia."
    )
    raw_answer = (
        '{"claims":[{"text":"O título menciona Pantanal, mas o parágrafo '
        'atribui 59 eventos ativos à Amazônia.",'
        '"evidence":[{"source":"S1",'
        '"quote":"EVENTOS DE FOGO: PANTANAL. '
        '59 eventos de fogo* ativos na Amazônia."}]}]}'
    )

    answer = _format_grounded_claims(
        raw_answer,
        {"S1": source_text},
        "Qual é o total combinado de eventos ativos?",
    )

    assert answer.endswith("[S1]")


def test_aggregate_conflict_is_reported_from_sources_without_llm_generation(
    monkeypatch,
):
    def unexpected_post(*_args, **_kwargs):
        raise AssertionError("Conflicting aggregate data should be handled directly.")

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr("src.groq_client.requests.post", unexpected_post)
    chunks = [
        {
            "source_file": "boletim.pdf",
            "page_number": 2,
            "content": (
                "EVENTOS DE FOGO: AMAZÔNIA. "
                "1.862 eventos de fogo ativos na Amazônia."
            ),
        },
        {
            "source_file": "boletim.pdf",
            "page_number": 3,
            "content": (
                "EVENTOS DE FOGO: PANTANAL. "
                "59 eventos de fogo* ativos na Amazônia. "
                "O Pantanal totalizou 1.481 ocorrências."
            ),
        },
        {
            "source_file": "boletim.pdf",
            "page_number": 4,
            "content": (
                "EVENTOS DE FOGO: PANTANAL. "
                "1.410 eventos de fogo* ativos no Cerrado."
            ),
        },
    ]

    answer, _sources = answer_with_groq(
        "Qual é o total combinado de eventos de fogo ativos nos três biomas?",
        chunks,
    )

    assert "título da seção menciona pantanal" in answer.casefold()
    assert "59 eventos ativos ao bioma Amazônia" in answer
    assert "1.481 ocorrências" in answer
    assert "1.410 eventos ativos ao bioma Cerrado" in answer
    assert "total combinado confiável" in answer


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
