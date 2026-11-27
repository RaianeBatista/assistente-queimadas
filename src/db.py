import os

import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

CONFLITO = "latitude,longitude,acq_date,acq_time,satellite"


def get_client():
    load_dotenv()
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SECRET_KEY")
    if not url or not key:
        raise RuntimeError("Defina SUPABASE_URL e SUPABASE_SECRET_KEY no .env")
    return create_client(url, key)


def para_registros(focos: pd.DataFrame) -> list[dict]:
    """Converte o DataFrame do FIRMS em linhas prontas para a tabela."""
    registros = []
    for linha in focos.itertuples(index=False):
        hhmm = str(int(linha.acq_time)).zfill(4)   # 427 -> "0427"
        registros.append({
            "latitude": float(linha.latitude),
            "longitude": float(linha.longitude),
            "acq_date": str(linha.acq_date),
            "acq_time": hhmm,
            "satellite": str(linha.satellite),
            "confidence": str(linha.confidence),
            "frp": None if pd.isna(linha.frp) else float(linha.frp),
            "adquirido_em": f"{linha.acq_date}T{hhmm[:2]}:{hhmm[2:]}:00+00:00",
        })
    return registros


def salvar_focos(client, focos: pd.DataFrame, lote: int = 500) -> int:
    registros = para_registros(focos)
    for i in range(0, len(registros), lote):
        client.table("focos_calor").upsert(
            registros[i : i + lote], on_conflict=CONFLITO
        ).execute()
    return len(registros)