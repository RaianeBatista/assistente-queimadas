from scripts.evaluate_retrieval import score_case


def test_score_case_reports_rank_and_evidence_for_expected_page():
    case = {
        "id": "case",
        "expected_source": "boletim.pdf",
        "expected_pages": [2],
        "expected_terms": ["três detecções", "focos de calor"],
    }
    results = [
        {"source_file": "outro.pdf", "page_number": 2, "content": "irrelevante"},
        {
            "source_file": "boletim.pdf",
            "page_number": 2,
            "content": "São necessárias tres deteccoes de focos de calor.",
        },
    ]

    score = score_case(case, results)

    assert score == {
        "id": "case",
        "rank": 2,
        "hit": True,
        "reciprocal_rank": 0.5,
        "evidence_found": True,
    }


def test_score_case_does_not_count_terms_from_an_unexpected_page():
    case = {
        "id": "case",
        "expected_source": "boletim.pdf",
        "expected_pages": [2],
        "expected_terms": ["tres deteccoes", "focos de calor"],
    }
    results = [
        {
            "source_file": "boletim.pdf",
            "page_number": 1,
            "content": "tres deteccoes de focos de calor",
        }
    ]

    score = score_case(case, results)

    assert score["hit"] is False
    assert score["evidence_found"] is False
    assert score["reciprocal_rank"] == 0.0
