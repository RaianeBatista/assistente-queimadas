import pandas as pd
from fastapi.testclient import TestClient

from src import api


client = TestClient(api.app)


def test_health_returns_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_returns_map_and_assistant():
    response = client.get("/")

    assert response.status_code == 200
    assert "Focos de calor" in response.text
    assert "/api/fires" in response.text
    assert "/api/assistant" in response.text
    assert 'id="chat-history"' in response.text
    assert "user-message" in response.text
    assert "scrollIntoView" in response.text


def test_api_fires_returns_nasa_locations(monkeypatch):
    monkeypatch.setenv("NASA_FIRMS_MAP_KEY", "test-key")
    monkeypatch.setattr(
        api,
        "buscar_focos",
        lambda key, uf=None, municipio=None: pd.DataFrame(
            [
                {
                    "latitude": -5.1,
                    "longitude": -53.2,
                    "acq_date": "2026-11-28",
                    "acq_time": "0415",
                    "confidence": "h",
                    "frp": 12.5,
                }
            ]
        ),
    )

    response = client.get(
        "/api/fires",
        params={"uf": "PA", "municipality": "Itaituba"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "count": 1,
        "fires": [
            {
                "latitude": -5.1,
                "longitude": -53.2,
                "acq_date": "2026-11-28",
                "acq_time": "0415",
                "confidence": "h",
                "frp": 12.5,
            }
        ],
    }


def test_assistant_answers_using_current_filtered_fires(monkeypatch):
    observed = {}
    data = pd.DataFrame(
        [
            {
                "latitude": -5.1,
                "longitude": -53.2,
                "acq_date": "2026-11-28",
                "acq_time": "0415",
                "confidence": "h",
                "frp": 12.5,
            }
        ]
    )
    monkeypatch.setattr(api, "_fetch_fires", lambda uf, municipality: data)

    def fake_answer(question, chunks):
        observed["question"] = question
        observed["evidence"] = chunks[0]["content"]
        return "Há uma detecção com FRP de 12,50 MW. [S1]", []

    monkeypatch.setattr(api, "answer_with_groq", fake_answer)

    response = client.post(
        "/api/assistant",
        json={
            "question": "Qual foi a maior potência detectada?",
            "uf": "PA",
            "municipality": "Itaituba",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "answer": "Há uma detecção com FRP de 12,50 MW. [S1]",
        "count": 1,
    }
    assert "latitude -5.10000, longitude -53.20000" in observed["evidence"]
    assert "Total de focos detectados na consulta: 1." in observed["evidence"]


def test_assistant_does_not_call_groq_when_no_fires(monkeypatch):
    monkeypatch.setattr(
        api,
        "_fetch_fires",
        lambda uf, municipality: pd.DataFrame(),
    )
    monkeypatch.setattr(
        api,
        "answer_with_groq",
        lambda *_args: (_ for _ in ()).throw(AssertionError("Groq should not run")),
    )

    response = client.post(
        "/api/assistant",
        json={"question": "Há focos detectados?", "uf": "PA"},
    )

    assert response.status_code == 200
    assert response.json()["count"] == 0
    assert "não retornou focos" in response.json()["answer"]


def test_assistant_rejects_empty_question():
    response = client.post("/api/assistant", json={"question": " "})

    assert response.status_code == 422
