import hashlib
import math
import os
import re
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv
from pypdf import PdfReader

EMBEDDING_DIMENSIONS = 768
EMBEDDING_MODEL_DEFAULT = "embeddinggemma"
OLLAMA_URL_DEFAULT = "http://localhost:11434"
CHUNK_SIZE_CHARS = 1200
CHUNK_OVERLAP_CHARS = 150
SECTION_CONTEXT_PATTERN = re.compile(r"EVENTOS DE FOGO:\s*[^\W\d_]+", re.IGNORECASE)


def chunk_text(
    text: str,
    max_chars: int = CHUNK_SIZE_CHARS,
    overlap_chars: int = CHUNK_OVERLAP_CHARS,
) -> list[str]:
    if max_chars < 1:
        raise ValueError("max_chars precisa ser maior que zero.")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("overlap_chars precisa estar entre zero e max_chars.")

    words = text.split()
    chunks = []
    start = 0

    while start < len(words):
        end = start
        chunk_length = 0
        while end < len(words):
            added_length = len(words[end]) + (1 if end > start else 0)
            if end > start and chunk_length + added_length > max_chars:
                break
            chunk_length += added_length
            end += 1

        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break

        next_start = end
        overlap_length = 0
        while next_start > start and overlap_length < overlap_chars:
            next_start -= 1
            overlap_length += len(words[next_start]) + (1 if overlap_length else 0)
        start = max(start + 1, next_start)

    return chunks


def extract_section_context(page_text: str) -> str:
    match = SECTION_CONTEXT_PATTERN.search(page_text)
    return match.group(0) if match else ""


def extract_pdf_chunks(
    pdf_path: Path,
) -> tuple[list[dict[str, Any]], int, list[int]]:
    reader = PdfReader(str(pdf_path))
    if reader.is_encrypted:
        raise RuntimeError(f"O PDF '{pdf_path.name}' está protegido por senha.")

    file_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    chunks = []
    pages_without_text = []

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        page_text = " ".join(page_text.split())
        section_context = extract_section_context(page_text)
        page_chunks = chunk_text(page_text)
        if not page_chunks:
            pages_without_text.append(page_number)
            continue

        for chunk_index, content in enumerate(page_chunks):
            if section_context and section_context.casefold() not in content.casefold():
                content = f"{section_context}. {content}"
            chunks.append(
                {
                    "source_file": pdf_path.name,
                    "file_hash": file_hash,
                    "page_number": page_number,
                    "chunk_index": chunk_index,
                    "content": content,
                }
            )

    if not chunks:
        raise RuntimeError(
            f"Nenhum texto foi extraído de '{pdf_path.name}'. "
            "Se o PDF for uma digitalização, será necessário adicionar OCR."
        )

    return chunks, len(reader.pages), pages_without_text


def create_embeddings(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    load_dotenv()
    base_url = os.getenv("OLLAMA_BASE_URL", OLLAMA_URL_DEFAULT).rstrip("/")
    model = os.getenv("OLLAMA_EMBEDDING_MODEL", EMBEDDING_MODEL_DEFAULT)

    try:
        response = requests.post(
            f"{base_url}/api/embed",
            json={"model": model, "input": texts},
            timeout=120,
        )
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Falha ao conectar com Ollama ({type(exc).__name__}). "
            "Confirme que Ollama está em execução."
        ) from None

    if response.status_code != 200:
        raise RuntimeError(
            f"Ollama retornou HTTP {response.status_code} ao gerar embeddings. "
            f"Confirme o modelo '{model}' e execute `ollama pull {model}`."
        )

    try:
        payload = response.json()
    except ValueError:
        raise RuntimeError("Ollama retornou uma resposta JSON inválida.") from None

    embeddings = payload.get("embeddings") if isinstance(payload, dict) else None
    if not isinstance(embeddings, list) or len(embeddings) != len(texts):
        raise RuntimeError("Ollama retornou uma quantidade inválida de embeddings.")

    normalized_embeddings = []
    for embedding in embeddings:
        if not isinstance(embedding, list) or len(embedding) != EMBEDDING_DIMENSIONS:
            actual_dimensions = len(embedding) if isinstance(embedding, list) else 0
            raise RuntimeError(
                f"O modelo '{model}' gerou vetores com {actual_dimensions} "
                f"dimensões; o banco espera {EMBEDDING_DIMENSIONS}."
            )
        if not all(
            isinstance(value, (int, float)) and math.isfinite(value)
            for value in embedding
        ):
            raise RuntimeError("Ollama retornou valores inválidos no embedding.")
        normalized_embeddings.append([float(value) for value in embedding])

    return normalized_embeddings


def upsert_document_chunks(
    client: Any,
    chunks: list[dict[str, Any]],
    embeddings: list[list[float]],
    batch_size: int = 100,
) -> int:
    if len(chunks) != len(embeddings):
        raise ValueError("Cada trecho precisa ter exatamente um embedding.")
    if batch_size < 1:
        raise ValueError("batch_size precisa ser maior que zero.")
    if not chunks:
        return 0

    source_file = chunks[0]["source_file"]
    file_hash = chunks[0]["file_hash"]
    if any(
        chunk["source_file"] != source_file or chunk["file_hash"] != file_hash
        for chunk in chunks
    ):
        raise ValueError("Uma gravação só pode conter trechos de um PDF.")

    records = [
        {**chunk, "embedding": embedding}
        for chunk, embedding in zip(chunks, embeddings)
    ]
    for start in range(0, len(records), batch_size):
        client.table("document_chunks").upsert(
            records[start : start + batch_size],
            on_conflict="source_file,file_hash,page_number,chunk_index",
        ).execute()

    client.table("document_chunks").delete().eq(
        "source_file", source_file
    ).neq("file_hash", file_hash).execute()
    return len(records)


def search_similar_chunks(
    client: Any,
    query: str,
    limit: int = 5,
) -> list[dict[str, Any]]:
    if not query.strip():
        raise ValueError("A pergunta não pode ficar vazia.")
    if limit < 1 or limit > 50:
        raise ValueError("limit precisa estar entre 1 e 50.")

    query_embedding = create_embeddings([query])[0]
    response = client.rpc(
        "match_document_chunks",
        {"query_embedding": query_embedding, "match_count": limit},
    ).execute()
    return response.data or []
