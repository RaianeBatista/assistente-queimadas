import argparse
import re
import sys
from pathlib import Path
from typing import Any

from src.db import get_client
from src.document_rag import search_similar_chunks
from src.groq_client import GroundedAnswerValidationError, answer_with_groq
from scripts.evaluate_retrieval import load_cases, normalize_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = PROJECT_ROOT / "evaluation" / "rag_cases.json"
CITATION_PATTERN = re.compile(r"\[S(\d+)\]", re.IGNORECASE)


def score_answer(
    case: dict[str, Any],
    answer: str,
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    checks = case["answer_checks"]
    normalized_answer = normalize_text(answer)
    cited_labels = {
        f"S{label.upper()}" for label in CITATION_PATTERN.findall(answer)
    }
    valid_labels = {source["label"] for source in sources}
    expected_pages = set(checks["citation_pages"])
    expected_source = case["expected_source"]

    required_groups = checks["must_include_any"]
    required_terms_pass = all(
        any(normalize_text(term) in normalized_answer for term in alternatives)
        for alternatives in required_groups
    )
    cited_sentences = [
        normalize_text(sentence)
        for sentence in re.split(r"(?<=\])(?:[.!?])?\s+|\n+", answer)
        if CITATION_PATTERN.search(sentence)
    ]
    cited_claims_pass = all(
        any(
            any(normalize_text(term) in sentence for term in alternatives)
            for sentence in cited_sentences
        )
        for alternatives in checks.get("must_cite_any", [])
    )
    cited_term_groups_pass = all(
        any(
            all(normalize_text(term) in sentence for term in term_group)
            for sentence in cited_sentences
        )
        for term_group in checks.get("must_cite_together", [])
    )
    forbidden_terms_pass = not any(
        normalize_text(term) in normalized_answer
        for term in checks["must_not_include"]
    )
    valid_citations_pass = bool(cited_labels) and cited_labels.issubset(valid_labels)
    expected_source_cited = any(
        source["label"] in cited_labels
        and source["source_file"] == expected_source
        and source["page_number"] in expected_pages
        for source in sources
    )

    checks_result = {
        "required_terms": required_terms_pass,
        "forbidden_terms": forbidden_terms_pass,
        "key_claims_cited": cited_claims_pass,
        "related_claims_cited_together": cited_term_groups_pass,
        "citation_labels_valid": valid_citations_pass,
        "expected_source_cited": expected_source_cited,
    }
    return {
        "id": case["id"],
        "passed": all(checks_result.values()),
        "checks": checks_result,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(
        description="Avalia respostas do Groq contra fatos e citações esperados."
    )
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument(
        "--case-id",
        action="append",
        help="Avalia somente este caso; pode ser informado mais de uma vez.",
    )
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 50:
        parser.error("--limit precisa estar entre 1 e 50.")

    cases = load_cases(args.cases)
    if args.case_id:
        requested_ids = set(args.case_id)
        cases = [case for case in cases if case["id"] in requested_ids]
        found_ids = {case["id"] for case in cases}
        missing_ids = requested_ids - found_ids
        if missing_ids:
            parser.error(f"Casos não encontrados: {', '.join(sorted(missing_ids))}")
    cases = [case for case in cases if "answer_checks" in case]

    client = get_client()
    results = []
    for case in cases:
        chunks = search_similar_chunks(client, case["question"], args.limit)
        if not chunks:
            print(f"{case['id']}: sem trechos recuperados")
            results.append({"id": case["id"], "passed": False, "checks": {}})
            continue

        try:
            answer, sources = answer_with_groq(case["question"], chunks)
        except GroundedAnswerValidationError as exc:
            print(f"\n--- {case['id']} ---")
            print(f"Resposta bloqueada pela validação: {exc}")
            results.append(
                {
                    "id": case["id"],
                    "passed": False,
                    "checks": {"grounded_output": False},
                }
            )
            continue

        score = score_answer(case, answer, sources)
        results.append(score)
        print(f"\n--- {case['id']} ---")
        print(answer)
        print(
            "Verificações: "
            + ", ".join(
                f"{name}={'ok' if passed else 'falhou'}"
                for name, passed in score["checks"].items()
            )
        )

    if not results:
        parser.error("Nenhum caso de avaliação de resposta foi selecionado.")

    passed_count = sum(result["passed"] for result in results)
    print(f"\nCasos aprovados: {passed_count}/{len(results)}")
    if passed_count != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
