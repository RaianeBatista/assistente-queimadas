from scripts.evaluate_answers import score_answer
from scripts.evaluate_retrieval import normalize_text


def test_normalize_text_canonicalizes_thousands_and_percent_spacing():
    assert normalize_text("1\u202f862 eventos 394\u202f%") == "1862 eventos 394%"


def test_score_answer_checks_facts_and_citation_page():
    case = {
        "id": "case",
        "expected_source": "boletim.pdf",
        "answer_checks": {
            "must_include_any": [["1.481", "1481"], ["394%"]],
            "must_not_include": ["26.111"],
            "must_cite_any": [["1.481", "1481"], ["394%"]],
            "citation_pages": [3],
        },
    }
    sources = [
        {"label": "S1", "source_file": "boletim.pdf", "page_number": 3},
        {"label": "S2", "source_file": "boletim.pdf", "page_number": 4},
    ]

    score = score_answer(
        case,
        "Foram 1.481 ocorrências, aumento de 394% [S1].",
        sources,
    )

    assert score["passed"] is True


def test_score_answer_fails_when_number_or_source_citation_is_wrong():
    case = {
        "id": "case",
        "expected_source": "boletim.pdf",
        "answer_checks": {
            "must_include_any": [["1.481"], ["394%"]],
            "must_not_include": ["26.111"],
            "must_cite_any": [["1.481"], ["394%"]],
            "citation_pages": [3],
        },
    }
    sources = [
        {"label": "S1", "source_file": "boletim.pdf", "page_number": 4},
    ]

    score = score_answer(
        case,
        "Foram 26.111 ocorrências, aumento de 394% [S9].",
        sources,
    )

    assert score["passed"] is False
    assert score["checks"]["required_terms"] is False
    assert score["checks"]["forbidden_terms"] is False
    assert score["checks"]["key_claims_cited"] is False
    assert score["checks"]["citation_labels_valid"] is False
    assert score["checks"]["expected_source_cited"] is False


def test_score_answer_requires_related_terms_in_the_same_cited_sentence():
    case = {
        "id": "case",
        "expected_source": "boletim.pdf",
        "answer_checks": {
            "must_include_any": [],
            "must_not_include": [],
            "must_cite_any": [],
            "must_cite_together": [["59", "Amazônia"]],
            "citation_pages": [3],
        },
    }
    sources = [{"label": "S1", "source_file": "boletim.pdf", "page_number": 3}]

    answer = "Há 59 eventos ativos [S1]. O texto menciona a Amazônia [S1]."

    score = score_answer(case, answer, sources)

    assert score["passed"] is False
    assert score["checks"]["related_claims_cited_together"] is False
