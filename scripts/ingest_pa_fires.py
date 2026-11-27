import os

from dotenv import load_dotenv

from src.db import get_client, salvar_focos
from src.nasa_firms import buscar_focos


def main() -> None:
    load_dotenv()
    map_key = os.getenv("NASA_FIRMS_MAP_KEY")
    if not map_key:
        raise RuntimeError("Defina NASA_FIRMS_MAP_KEY no arquivo .env")

    focos = buscar_focos(map_key, uf="PA")
    print("Registros enviados para o Supabase:", salvar_focos(get_client(), focos))


if __name__ == "__main__":
    main()
