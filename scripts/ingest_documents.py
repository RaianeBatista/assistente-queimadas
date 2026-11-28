import argparse
from pathlib import Path

from dotenv import load_dotenv

from src.db import get_client
from src.document_rag import (
    create_embeddings,
    extract_pdf_chunks,
    upsert_document_chunks,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EMBEDDING_BATCH_SIZE = 16


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extrai e indexa PDFs no Supabase usando embeddings do Ollama."
    )
    parser.add_argument(
        "pdfs",
        nargs="*",
        type=Path,
        help="PDFs para indexar. Sem argumentos, usa os PDFs da raiz do projeto.",
    )
    args = parser.parse_args()
    pdf_paths = args.pdfs or sorted(PROJECT_ROOT.glob("*.pdf"))
    if not pdf_paths:
        parser.error("Nenhum PDF foi informado ou encontrado na raiz do projeto.")

    resolved_paths = [
        path if path.is_absolute() else PROJECT_ROOT / path for path in pdf_paths
    ]
    for path in resolved_paths:
        if not path.is_file():
            parser.error(f"Arquivo não encontrado: {path}")
        if path.suffix.lower() != ".pdf":
            parser.error(f"O arquivo não é PDF: {path}")

    load_dotenv()
    client = get_client()

    for pdf_path in resolved_paths:
        print(f"Lendo {pdf_path.name}...")
        chunks, page_count, pages_without_text = extract_pdf_chunks(pdf_path)
        if pages_without_text:
            pages = ", ".join(str(page) for page in pages_without_text)
            print(f"Aviso: páginas sem texto extraível: {pages}")

        embeddings = []
        for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
            batch = chunks[start : start + EMBEDDING_BATCH_SIZE]
            embeddings.extend(
                create_embeddings([chunk["content"] for chunk in batch])
            )

        saved = upsert_document_chunks(client, chunks, embeddings)
        print(
            f"Indexado: {pdf_path.name} | páginas: {page_count} | "
            f"trechos salvos: {saved}"
        )


if __name__ == "__main__":
    main()
