import pandas as pd
from shapely.geometry import box

from src import nasa_firms
from src.nasa_firms import filter_fires, normalize_name


def test_normalize_name_removes_accents_and_ignores_case():
    assert normalize_name("ÁGUA") == "agua"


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

    filtered = nasa_firms.buscar_focos("test-key", uf="PA")

    assert list(filtered.index) == [0]
