import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from src.db import get_client
from src.document_rag import search_similar_chunks

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = PROJECT_ROOT / "evaluation" / "rag_cases.json"


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    without_accents = "".join(
        char for char in normalized if unicodedata.category(char) != "Mn"
    )
    normalized_text = " ".join(without_accents.casefold().split())
    normalized_text = re.sub(
        r"(?<=\d)[., ](?=\d{3}(?:\D|$))",
        "",
        normalized_text,
    )
    return re.sub(r"(?<=\d)\s+%", "%", normalized_text)


def score_case(
    case: dict[str, Any],
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    expected_source = case["expected_source"]
    expected_pages = set(case["expected_pages"])
    expected_terms = [
        normalize_text(term) for term in case.get("expected_terms", [])
    ]

    rank = None
    evidence_found = False
    for result_rank, result in enumerate(results, start=1):
        is_relevant = (
            result["source_file"] == expected_source
            and result["page_number"] in expected_pages
        )
        if is_relevant and rank is None:
            rank = result_rank
        if is_relevant:
            content = normalize_text(result["content"])
            if all(term in content for term in expected_terms):
                evidence_found = True

    return {
        "id": case["id"],
        "rank": rank,
        "hit": rank is not None,
        "reciprocal_rank": 1 / rank if rank is not None else 0.0,
        "evidence_found": evidence_found,
    }


def load_cases(path: Path) -> list[dict[str, Any]]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"O arquivo de avaliação está vazio ou inválido: {path}")
    return cases


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Avalia a recuperação de trechos sem chamar o Groq."
    )
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 50:
        parser.error("--limit precisa estar entre 1 e 50.")

    cases = load_cases(args.cases)
    client = get_client()
    scores = []
    for case in cases:
        results = search_similar_chunks(client, case["question"], args.limit)
        score = score_case(case, results)
        scores.append(score)
        rank = score["rank"] if score["rank"] is not None else "-"
        evidence = "sim" if score["evidence_found"] else "não"
        print(
            f"{score['id']}: hit={'sim' if score['hit'] else 'não'}, "
            f"posição={rank}, evidência textual={evidence}"
        )

    count = len(scores)
    hit_count = sum(score["hit"] for score in scores)
    evidence_count = sum(score["evidence_found"] for score in scores)
    mean_reciprocal_rank = sum(
        score["reciprocal_rank"] for score in scores
    ) / count
    print(f"\nHit@{args.limit}: {hit_count}/{count} ({hit_count / count:.0%})")
    print(f"MRR@{args.limit}: {mean_reciprocal_rank:.3f}")
    print(
        f"Evidência textual@{args.limit}: {evidence_count}/{count} "
        f"({evidence_count / count:.0%})"
    )


if __name__ == "__main__":
    main()
