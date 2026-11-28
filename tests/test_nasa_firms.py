import pandas as pd
from shapely.geometry import box

from src import nasa_firms
from src.nasa_firms import filter_fires, normalize_name


def test_normalize_name_removes_accents_and_ignores_case():
    assert normalize_name("ÁGUA") == "agua"


def test_get_state_uf_accepts_abbreviation_and_full_name_case_insensitively():
    assert nasa_firms.get_state_uf("pA") == "PA"
    assert nasa_firms.get_state_uf("pArÁ") == "PA"
    assert nasa_firms.get_state_uf("PARA") == "PA"


def test_choose_filters_accepts_full_state_name_and_mixed_case_municipality(
    monkeypatch,
):
    responses = iter(["pArÁ", "iTaItUbA"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(responses))

    assert nasa_firms.choose_filters() == ("PA", "iTaItUbA")


def test_choose_filters_accepts_full_state_name_with_todas(monkeypatch):
    responses = iter(["tOdAs", "pArÁ/iTaItUbA"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(responses))

    assert nasa_firms.choose_filters() == ("PA", "iTaItUbA")


def test_get_municipality_code_ignores_case_and_accents(monkeypatch):
    monkeypatch.setattr(
        nasa_firms,
        "request_json",
        lambda *_args: [{"nome": "Água Azul do Norte", "id": 1500347}],
    )

    assert nasa_firms.get_municipality_code("PA", "agua azul DO NORTE") == "1500347"


def test_filter_fires_keeps_points_inside_or_on_boundary():
    fires = pd.DataFrame(
        {
            "longitude": [0.5, 1.1, 1.0, 0.5],
            "latitude": [0.5, 0.5, 0.5, float("nan")],
        }
    )

    filtered = filter_fires(fires, box(0, 0, 1, 1))

    assert list(filtered.index) == [0, 2]


def test_buscar_focos_applies_selected_state_boundary(monkeypatch):
    fires = pd.DataFrame(
        {
            "longitude": [0.5, 1.5],
            "latitude": [0.5, 0.5],
        }
    )
    monkeypatch.setattr(nasa_firms, "get_state_geometry", lambda uf, code: box(0, 0, 1, 1))
    monkeypatch.setattr(nasa_firms, "fetch_fires", lambda map_key: fires)

    filtered = nasa_firms.buscar_focos("test-key", uf="pArá")

    assert list(filtered.index) == [0]
