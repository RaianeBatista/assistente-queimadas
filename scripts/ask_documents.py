import argparse
import sys

from src.db import get_client
from src.document_rag import search_similar_chunks
from src.groq_client import GroundedAnswerValidationError, answer_with_groq


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(
        description="Responde uma pergunta usando os PDFs indexados como fontes."
    )
    parser.add_argument("question", help="Pergunta sobre o conteúdo dos PDFs.")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 50:
        parser.error("--limit precisa estar entre 1 e 50.")

    chunks = search_similar_chunks(get_client(), args.question, args.limit)
    if not chunks:
        print("Não encontrei trechos. Confira se os PDFs já foram indexados.")
        return

    try:
        answer, sources = answer_with_groq(args.question, chunks)
    except GroundedAnswerValidationError as exc:
        parser.exit(1, f"Resposta não exibida: {exc}\n")

    print(answer)
    print("\nTrechos consultados:")
    for source in sources:
        print(
            f"[{source['label']}] {source['source_file']}, "
            f"página {source['page_number']}"
        )


if __name__ == "__main__":
    main()
