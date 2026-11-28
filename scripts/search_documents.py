import argparse

from src.db import get_client
from src.document_rag import search_similar_chunks


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Busca trechos semanticamente semelhantes nos PDFs indexados."
    )
    parser.add_argument("query", help="Pergunta ou assunto para buscar nos PDFs.")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 50:
        parser.error("--limit precisa estar entre 1 e 50.")

    results = search_similar_chunks(get_client(), args.query, args.limit)
    if not results:
        print("Nenhum trecho encontrado. Confira se os PDFs já foram indexados.")
        return

    for index, result in enumerate(results, start=1):
        similarity = float(result["similarity"])
        print(
            f"[{index}] {result['source_file']} | página "
            f"{result['page_number']} | similaridade {similarity:.3f}"
        )
        print(result["content"])
        print()


if __name__ == "__main__":
    main()
