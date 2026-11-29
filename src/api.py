import math
import os

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

from src.nasa_firms import buscar_focos
from src.groq_client import GroundedAnswerValidationError, answer_with_groq

app = FastAPI(title="Focos de Calor - Região Norte", version="0.2.0")


PAGE = """
<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Focos de Calor - Região Norte</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
  <style>
    :root { color-scheme: light; font-family: Arial, sans-serif; }
    body { margin: 0; background: #f5f7f8; color: #17202a; }
    header { padding: 18px 24px; background: #16324f; color: white; }
    main { max-width: 1100px; margin: 20px auto; padding: 0 16px 30px; }
    form { display: flex; gap: 10px; align-items: end; flex-wrap: wrap; background: white; padding: 14px; border-radius: 8px; }
    label { display: grid; gap: 5px; font-size: 14px; }
    select, input, button { box-sizing: border-box; height: 40px; border: 1px solid #bcc6d1; border-radius: 6px; padding: 0 10px; }
    button { background: #d9480f; color: white; border: 0; padding: 0 18px; cursor: pointer; }
    button:disabled { opacity: .65; cursor: wait; }
    #map { height: 520px; margin-top: 16px; border-radius: 8px; }
    #status { margin: 12px 0 0; min-height: 24px; }
    .warning { padding: 10px; background: #fff3cd; border-radius: 6px; }
    #assistant { margin-top: 18px; padding: 16px; background: white; border-radius: 8px; }
    #chat-history { display: flex; flex-direction: column; gap: 12px; margin: 18px 0; }
    .chat-message { max-width: 80%; padding: 12px 14px; border-radius: 12px; white-space: pre-wrap; line-height: 1.5; }
    .user-message { align-self: flex-end; background: #dceeff; }
    .assistant-message { align-self: flex-start; background: #f0f2f4; }
    #ask-form { align-items: end; }
    #question { flex: 1; min-width: 240px; min-height: 42px; max-height: 140px; padding: 10px; resize: vertical; font: inherit; }
  </style>
</head>
<body>
  <header><h1 style="margin:0;font-size:22px">Focos de calor na Região Norte</h1></header>
  <main>
    <form id="filters">
      <label>Estado
        <select id="uf">
          <option value="">Toda a Região Norte</option>
          <option value="AC">Acre</option><option value="AP">Amapá</option>
          <option value="AM">Amazonas</option><option value="PA">Pará</option>
          <option value="RO">Rondônia</option><option value="RR">Roraima</option>
          <option value="TO">Tocantins</option>
        </select>
      </label>
      <label>Município (opcional)
        <input id="municipality" placeholder="Ex.: Itaituba">
      </label>
      <button id="search" type="submit">Mostrar focos</button>
    </form>
    <p id="status"></p>
    <div id="map"></div>
    <section id="assistant">
      <h2 style="margin-top:0;font-size:18px">Pergunte sobre os focos</h2>
      <p>As respostas usam uma nova consulta dos dados da NASA com os filtros selecionados. Focos de calor são detecções de satélite, não incêndios confirmados.</p>
      <div id="chat-history" role="log" aria-live="polite" aria-relevant="additions"></div>
      <form id="ask-form">
        <label for="question" style="flex:1">Sua pergunta
          <textarea id="question" maxlength="300" rows="2" placeholder="Ex.: Qual foi o foco com maior potência detectada?" required></textarea>
        </label>
        <button id="ask-button" type="submit">Perguntar</button>
      </form>
    </section>
  </main>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const map = L.map('map').setView([-6, -56], 4);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18,
      attribution: '&copy; OpenStreetMap'
    }).addTo(map);
    let markers = L.layerGroup().addTo(map);

    document.getElementById('filters').addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = document.getElementById('search');
      const status = document.getElementById('status');
      const uf = document.getElementById('uf').value;
      const municipality = document.getElementById('municipality').value.trim();
      const params = new URLSearchParams();
      if (uf) params.set('uf', uf);
      if (municipality) params.set('municipality', municipality);

      button.disabled = true;
      status.textContent = 'Consultando a NASA FIRMS...';
      markers.clearLayers();
      try {
        const response = await fetch('/api/fires?' + params.toString());
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Erro ao consultar focos.');

        status.textContent = data.count + ' focos encontrados. Fonte: NASA FIRMS (VIIRS NOAA-21).';
        data.fires.forEach((fire) => {
          L.circleMarker([fire.latitude, fire.longitude], {
            radius: 5,
            color: '#d9480f',
            fillColor: '#ff922b',
            fillOpacity: 0.75
          }).bindPopup(
            '<b>' + fire.acq_date + ' ' + fire.acq_time + ' UTC</b><br>' +
            'Confiança: ' + (fire.confidence || 'não informada') +
            (fire.frp ? '<br>Potência: ' + fire.frp + ' MW' : '')
          ).addTo(markers);
        });

        if (data.fires.length) {
          const bounds = data.fires.map((fire) => [fire.latitude, fire.longitude]);
          map.fitBounds(bounds, { maxZoom: 9, padding: [20, 20] });
        }
      } catch (error) {
        status.className = 'warning';
        status.textContent = error.message;
      } finally {
        button.disabled = false;
      }
    });

    document.getElementById('ask-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = document.getElementById('ask-button');
      const questionInput = document.getElementById('question');
      const question = questionInput.value.trim();
      if (!question) return;
      const body = {
        question,
        uf: document.getElementById('uf').value || null,
        municipality: document.getElementById('municipality').value.trim() || null
      };

      const history = document.getElementById('chat-history');
      const userMessage = document.createElement('div');
      userMessage.className = 'chat-message user-message';
      userMessage.textContent = question;
      history.appendChild(userMessage);
      questionInput.value = '';

      const assistantMessage = document.createElement('div');
      assistantMessage.className = 'chat-message assistant-message';
      assistantMessage.textContent = 'Consultando os dados atuais e preparando a resposta...';
      history.appendChild(assistantMessage);
      button.disabled = true;
      assistantMessage.scrollIntoView({ behavior: 'smooth', block: 'end' });
      try {
        const response = await fetch('/api/assistant', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Erro ao responder.');
        assistantMessage.textContent = data.answer + '\\n\\nFonte: NASA FIRMS (VIIRS NOAA-21).';
      } catch (error) {
        assistantMessage.classList.add('warning');
        assistantMessage.textContent = error.message;
      } finally {
        button.disabled = false;
        assistantMessage.scrollIntoView({ behavior: 'smooth', block: 'end' });
      }
    });
  </script>
</body>
</html>
"""


class AssistantRequest(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    uf: str | None = None
    municipality: str | None = None

    @field_validator("question")
    @classmethod
    def validate_question(cls, question: str) -> str:
        if not question.strip():
            raise ValueError("A pergunta não pode ficar vazia.")
        return question.strip()


def _fire_rows(data: pd.DataFrame) -> list[dict]:
    columns = [
        "latitude",
        "longitude",
        "acq_date",
        "acq_time",
        "confidence",
        "frp",
    ]
    available_columns = [column for column in columns if column in data.columns]
    rows = data[available_columns].to_dict("records")
    valid_rows = []
    for row in rows:
        for coordinate in ("latitude", "longitude"):
            try:
                value = float(row[coordinate])
            except (KeyError, TypeError, ValueError):
                row[coordinate] = None
            else:
                row[coordinate] = value if math.isfinite(value) else None

        if row.get("latitude") is None or row.get("longitude") is None:
            continue

        for value_name in ("frp",):
            try:
                value = float(row[value_name])
            except (KeyError, TypeError, ValueError):
                row[value_name] = None
            else:
                row[value_name] = value if math.isfinite(value) else None
        valid_rows.append(
            {
                key: value.item() if hasattr(value, "item") else value
                for key, value in row.items()
                if not pd.isna(value)
            }
        )
    return valid_rows


def _fire_evidence(rows: list[dict]) -> str:
    confidence_counts = {}
    for row in rows:
        confidence = str(row.get("confidence") or "não informada")
        confidence_counts[confidence] = confidence_counts.get(confidence, 0) + 1

    details = [
        f"Total de focos detectados na consulta: {len(rows)}.",
        "Fonte: NASA FIRMS, satélite VIIRS NOAA-21; período de até 2 dias.",
        "Um foco de calor é uma detecção térmica por satélite e não confirma um incêndio.",
    ]
    if confidence_counts:
        confidence_summary = ", ".join(
            f"{confidence}: {count}"
            for confidence, count in sorted(confidence_counts.items())
        )
        details.append(f"Confiança reportada: {confidence_summary}.")

    valid_frp_rows = []
    for row in rows:
        try:
            frp = float(row["frp"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(frp):
            valid_frp_rows.append((frp, row))

    if valid_frp_rows:
        details.append(
            "Até 10 detecções com maior FRP (potência radiativa do fogo, "
            "não tamanho da área queimada):"
        )
        for frp, row in sorted(
            valid_frp_rows, key=lambda item: item[0], reverse=True
        )[:10]:
            details.append(
                f"FRP {frp:.2f} MW; latitude {float(row['latitude']):.5f}, "
                f"longitude {float(row['longitude']):.5f}; "
                f"data {row.get('acq_date', 'não informada')}, "
                f"hora {row.get('acq_time', 'não informada')} UTC; "
                f"confiança {row.get('confidence') or 'não informada'}."
            )
        details.append(
            "As coordenadas disponíveis acima são somente das até 10 detecções "
            "com maior FRP; não invente coordenadas nem atribua dados a outros focos."
        )
    else:
        details.append("Nenhuma detecção tem valor FRP disponível.")
    return "\n".join(details)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
@app.get("/ask", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(PAGE)


@app.get("/api/fires")
def fires(
    uf: str | None = Query(default=None),
    municipality: str | None = Query(default=None),
) -> dict:
    data = _fetch_fires(uf, municipality)
    records = _fire_rows(data)
    return {"count": len(records), "fires": records}


def _fetch_fires(uf: str | None, municipality: str | None) -> pd.DataFrame:
    load_dotenv()
    map_key = os.getenv("NASA_FIRMS_MAP_KEY")
    if not map_key:
        raise HTTPException(
            status_code=503,
            detail="A chave NASA_FIRMS_MAP_KEY não está configurada.",
        )

    try:
        data = buscar_focos(
            map_key,
            uf=uf or None,
            municipio=municipality or None,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return data


@app.post("/api/assistant")
def ask_about_fires(request: AssistantRequest) -> dict:
    data = _fetch_fires(request.uf, request.municipality)
    rows = _fire_rows(data)
    if not rows:
        return {
            "answer": (
                "A NASA FIRMS não retornou focos para os filtros selecionados "
                "nesta consulta. Isso não prova que não haja fogo na região."
            ),
            "count": 0,
        }

    chunk = {
        "source_file": "NASA FIRMS - VIIRS NOAA-21",
        "page_number": 1,
        "content": _fire_evidence(rows),
    }
    try:
        answer, _sources = answer_with_groq(request.question, [chunk])
    except GroundedAnswerValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"answer": answer, "count": len(rows)}
