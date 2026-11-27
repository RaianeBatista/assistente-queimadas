import os

from dotenv import load_dotenv

from src.nasa_firms import fetch_fires


def main() -> None:
    load_dotenv()
    map_key = os.getenv("NASA_FIRMS_MAP_KEY")
    if not map_key:
        raise RuntimeError("Defina NASA_FIRMS_MAP_KEY no arquivo .env")

    bruto = fetch_fires(map_key)
    print("Linhas brutas da NASA (Região Norte):", len(bruto))
    if len(bruto):
        print("Datas:", sorted(bruto["acq_date"].unique()))
        print("Menor horário UTC:", bruto["acq_time"].min())


if __name__ == "__main__":
    main()
