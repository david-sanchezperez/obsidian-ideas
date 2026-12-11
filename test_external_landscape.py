"""Self-check mínimo: búsqueda externa (mockeada, sin red real) y formateo."""
from unittest.mock import patch

from external_landscape import (
    _clean_query,
    format_results,
    landscape_report,
    search_github_repos,
    search_hn,
)


def _mock_response(payload: dict):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return payload

    return FakeResponse()


def test_clean_query_keeps_few_keywords():
    assert _clean_query("Un bot de verificación de bulos, muy largo") == \
        "Un bot de verificación de bulos"


def test_search_github_repos_parses_items():
    payload = {"items": [{"full_name": "a/b", "stargazers_count": 10,
                           "description": "x", "html_url": "https://x"}]}
    with patch("external_landscape.httpx.get", return_value=_mock_response(payload)):
        repos = search_github_repos("query")
    assert repos == [{"name": "a/b", "stars": 10, "description": "x", "url": "https://x"}]


def test_search_hn_skips_hits_without_title():
    payload = {"hits": [{"title": "T", "points": 5, "objectID": "1"}, {"points": 2, "objectID": "2"}]}
    with patch("external_landscape.httpx.get", return_value=_mock_response(payload)):
        hits = search_hn("query")
    assert len(hits) == 1
    assert hits[0]["title"] == "T"


def test_format_results_no_hits():
    assert "sin resultados" in format_results([], [])


def test_landscape_report_includes_verdict():
    github_payload = {"items": []}
    hn_payload = {"hits": []}
    llm_payload = {"choices": [{"message": {"content": "No encontré nada parecido."}}]}

    def fake_get(url, **kwargs):
        return _mock_response(github_payload if "github" in url else hn_payload)

    with patch("external_landscape.httpx.get", side_effect=fake_get), \
         patch("external_landscape.httpx.post", return_value=_mock_response(llm_payload)):
        report = landscape_report("idea de prueba")

    assert report["verdict"] == "No encontré nada parecido."
    assert report["github"] == []
    assert report["hn"] == []
