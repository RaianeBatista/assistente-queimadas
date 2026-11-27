import pandas as pd

from src.db import para_registros


def test_para_registros_formata_hora_e_converte_tipos():
    focos = pd.DataFrame([{
        "latitude": -6.87, "longitude": -56.51, "acq_date": "2026-11-26",
        "acq_time": 427, "satellite": "N21", "confidence": "n", "frp": 1.21,
    }])
    registro = para_registros(focos)[0]
    assert registro["acq_time"] == "0427"
    assert registro["adquirido_em"] == "2026-11-26T04:27:00+00:00"