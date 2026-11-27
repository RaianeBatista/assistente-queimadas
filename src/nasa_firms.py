import io
import os
import unicodedata
from typing import Any

import pandas as pd
import requests
from dotenv import load_dotenv
from shapely.geometry import Point, shape
from shapely.ops import unary_union

NORTH_STATES = {
    "AC": "Acre",
    "AP": "Amapá",
    "AM": "Amazonas",
    "PA": "Pará",
    "RO": "Rondônia",
    "RR": "Roraima",
    "TO": "Tocantins",
}

# A caixa inclui toda a Região Norte; os limites do IBGE removem áreas externas.
NORTH_AREA = "-74,-14,-44,6"
SATELLITE = "VIIRS_NOAA21_NRT"
DAYS = 2
IBGE_BASE_URL = "https://servicodados.ibge.gov.br/api"
FIRMS_AREA_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"


def request_json(url: str, service: str) -> Any:
    try:
        response = requests.get(url, timeout=60)
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Falha ao consultar {service} ({type(exc).__name__})."
        ) from None

    if response.status_code != 200:
        raise RuntimeError(f"Falha ao consultar {service}: HTTP {response.status_code}.")

    try:
        return response.json()
    except ValueError:
        raise RuntimeError(f"{service} retornou uma resposta JSON inválida.") from None


def normalize_name(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    return "".join(char for char in normalized if unicodedata.category(char) != "Mn").casefold()


def get_municipality_code(uf: str, municipality_name: str) -> str:
    url = f"{IBGE_BASE_URL}/v1/localidades/estados/{uf}/municipios"
    municipalities = request_json(url, "a lista de municípios do IBGE")
    if not isinstance(municipalities, list):
        raise RuntimeError("O IBGE retornou uma lista de municípios inválida.")

    matches = [
        municipality
        for municipality in municipalities
        if normalize_name(municipality.get("nome", "")) == normalize_name(municipality_name)
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Município '{municipality_name}' não encontrado na UF {uf}."
        )
    return str(matches[0]["id"])


def get_state_geometry(uf: str, municipality_code: str | None = None):
    url = (
        f"{IBGE_BASE_URL}/v3/malhas/estados/{uf}"
        "?formato=application/vnd.geo+json&intrarregiao=municipio"
    )
    geojson = request_json(url, f"os limites geográficos do IBGE para {uf}")
    features = geojson.get("features", []) if isinstance(geojson, dict) else []
    geometries = [
        shape(feature["geometry"])
        for feature in features
        if municipality_code is None
        or str(feature.get("properties", {}).get("codarea", "")) == municipality_code
    ]
    if not geometries:
        raise RuntimeError(f"O IBGE não retornou limites geográficos para {uf}.")
    return unary_union(geometries)


def choose_filters() -> tuple[str | None, str | None]:
    print("Estados da Região Norte:")
    for uf, name in NORTH_STATES.items():
        print(f"  {uf} - {name}")

    while True:
        state_choice = input(
            "Digite uma UF para filtrar, ou TODAS para toda a Região Norte: "
        ).strip().upper()
        if state_choice in NORTH_STATES or state_choice in {"TODAS", "TODOS", "*"}:
            break
        print("Opção inválida. Informe uma das UFs listadas ou TODAS.")

    if state_choice in {"TODAS", "TODOS", "*"}:
        municipality_choice = input(
            "Município opcional (formato UF/Nome, ex.: PA/Itaituba; Enter para todos): "
        ).strip()
        if not municipality_choice:
            return None, None
        if "/" not in municipality_choice:
            raise ValueError("Informe o município no formato UF/Nome.")
        uf, name = (part.strip() for part in municipality_choice.split("/", 1))
        uf = uf.upper()
        if uf not in NORTH_STATES or not name:
            raise ValueError("Informe uma UF da Região Norte e o nome do município.")
    else:
        uf = state_choice
        name = input(
            f"Município opcional em {NORTH_STATES[uf]} (Enter para todo o estado): "
        ).strip()
        if not name:
            return uf, None

    return uf, name


def fetch_fires(map_key: str) -> pd.DataFrame:
    url = (
        f"{FIRMS_AREA_URL}/{map_key}/{SATELLITE}/{NORTH_AREA}/{DAYS}"
    )
    try:
        response = requests.get(url, timeout=120)
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Falha ao consultar NASA FIRMS ({type(exc).__name__})."
        ) from None

    if response.status_code != 200:
        raise RuntimeError(f"NASA FIRMS retornou HTTP {response.status_code}.")

    try:
        return pd.read_csv(io.StringIO(response.text))
    except pd.errors.EmptyDataError:
        raise RuntimeError("NASA FIRMS retornou um CSV vazio.") from None


def filter_fires(fires: pd.DataFrame, boundary) -> pd.DataFrame:
    coordinates = fires[["longitude", "latitude"]].apply(
        pd.to_numeric, errors="coerce"
    )
    inside_boundary = [
        pd.notna(longitude)
        and pd.notna(latitude)
        and boundary.covers(Point(longitude, latitude))
        for longitude, latitude in zip(
            coordinates["longitude"], coordinates["latitude"]
        )
    ]
    return fires.loc[inside_boundary].copy()


def buscar_focos(
    map_key: str | None, uf: str | None = None, municipio: str | None = None
) -> pd.DataFrame:
    if not map_key:
        raise RuntimeError("Defina NASA_FIRMS_MAP_KEY no arquivo .env")

    if uf:
        uf = uf.upper()
        if uf not in NORTH_STATES:
            raise ValueError(f"UF '{uf}' não pertence à Região Norte.")
        municipality_code = (
            get_municipality_code(uf, municipio) if municipio else None
        )
        boundary = get_state_geometry(uf, municipality_code)
    else:
        if municipio:
            raise ValueError("Informe a UF ao filtrar por município.")
        boundary = unary_union(
            [get_state_geometry(state_uf) for state_uf in NORTH_STATES]
        )

    return filter_fires(fetch_fires(map_key), boundary)


def main() -> None:
    load_dotenv()
    map_key = os.getenv("NASA_FIRMS_MAP_KEY")
    if not map_key:
        raise RuntimeError("Defina NASA_FIRMS_MAP_KEY no arquivo .env")

    uf, municipality_name = choose_filters()
    focos = buscar_focos(map_key, uf=uf, municipio=municipality_name)
    filter_label = NORTH_STATES[uf] if uf else "toda a Região Norte"
    if municipality_name:
        filter_label += f" / {municipality_name}"

    print(f"\nFiltro: {filter_label}")
    print(f"Focos encontrados: {len(focos)}")
    columns = [
        "latitude",
        "longitude",
        "acq_date",
        "acq_time",
        "confidence",
        "frp",
    ]
    print(focos[columns].head(10))


if __name__ == "__main__":
    main()
