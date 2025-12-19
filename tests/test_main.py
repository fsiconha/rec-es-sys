from __future__ import annotations

from typing import Any, Dict, Iterator

import pytest
from fastapi.testclient import TestClient

from app.es_client import get_es_client
from app.main import app


class FakeElasticsearch:
    async def search(
        self,
        index: str,
        query: Dict[str, Any],
        size: int,
    ) -> Dict[str, Any]:
        return {
            "hits": {
                "hits": [
                    {
                        "_id": "doc-1",
                        "_score": 1.5,
                        "_source": {
                            "id": "doc-1",
                            "title": "Titulo",
                            "content": "Conteudo de teste",
                            "model": "baseline",
                        },
                    }
                ]
            }
        }


@pytest.fixture
def test_client() -> Iterator[TestClient]:
    async def _fake_es_client() -> FakeElasticsearch:
        return FakeElasticsearch()

    app.dependency_overrides[get_es_client] = _fake_es_client
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_health_returns_ok(test_client: TestClient) -> None:
    response = test_client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "index" in payload


def test_recommendation_returns_document(test_client: TestClient) -> None:
    response = test_client.get("/recommendation", params={"query": "teste"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["query"] == "teste"
    assert len(payload["results"]) == 1
    doc = payload["results"][0]
    assert doc["id"] == "doc-1"
    assert doc["title"] == "Titulo"
    assert doc["model"] == "baseline"
    assert doc["score"] == 1.5
