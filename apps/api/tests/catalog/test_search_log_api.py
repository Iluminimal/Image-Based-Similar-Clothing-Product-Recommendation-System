"""Хайлтын тоон бүртгэл (`search_logs`): юуг бичдэг, юуг хэзээ ч бичдэггүй."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from angel.models import SearchLog
from angel.repositories.catalog.search_logs import SearchLogRepository
from tests.conftest import Api, ApiFactory
from tests.support.catalogue import make_jpeg

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("require_infra")]


async def rows(engine: AsyncEngine) -> list[tuple[str, int, bool]]:
    async with engine.connect() as connection:
        found = await connection.execute(
            text("SELECT kind, results, cached, duration_ms FROM search_logs ORDER BY id")
        )
        logged = found.all()
    assert all(row.duration_ms > 0 for row in logged)
    return [(row.kind, row.results, row.cached) for row in logged]


def upload() -> dict[str, tuple[str, bytes, str]]:
    return {"file": ("mine.jpg", make_jpeg(3), "image/jpeg")}


async def search_every_way(api: Api) -> list[int]:
    """Хайлтын бүх төрлийг нэг нэг удаа хийж, тус бүрийн үр дүнгийн тоог буцаана."""
    image = await api.client.post("/api/v1/search/image", files=upload(), data={"limit": "5"})
    garments = await api.client.post("/api/v1/search/garments", files=upload(), data={"limit": "3"})
    worded = await api.client.post(
        "/api/v1/search/text", json={"query": "secret words", "limit": 4}
    )
    hybrid = await api.client.post(
        "/api/v1/search/hybrid", files=upload(), data={"query": "secret shades", "limit": "2"}
    )
    product = api.entries[0].product_id
    similar = await api.client.get(
        f"/api/v1/products/{product}/similar", params={"query": "secret fabric", "limit": 6}
    )
    for response in (image, garments, worded, hybrid, similar):
        assert response.status_code == 200, response.text
    return [
        len(image.json()["results"]),
        sum(len(garment["results"]) for garment in garments.json()["garments"]),
        len(worded.json()["results"]),
        len(hybrid.json()["results"]),
        len(similar.json()["results"]),
    ]


async def test_each_kind_of_search_leaves_one_row_with_its_result_count(
    api_factory: ApiFactory, db_engine: AsyncEngine
) -> None:
    async with api_factory(seed_count=12) as api:
        counts = await search_every_way(api)

        kinds = ["image", "garments", "text", "hybrid", "similar"]
        assert await rows(db_engine) == [(k, n, False) for k, n in zip(kinds, counts, strict=True)]
        assert min(counts) > 0


async def test_the_similar_row_on_a_product_page_is_not_a_search(
    api_factory: ApiFactory, db_engine: AsyncEngine
) -> None:
    async with api_factory(seed_count=8) as api:
        product = api.entries[0].product_id
        page = await api.client.get(f"/api/v1/products/{product}/similar")
        browsing = await api.client.get("/api/v1/products", params={"q": "shirt"})
        frame = await api.client.post("/api/v1/search/detect", files=upload())

        assert (page.status_code, browsing.status_code, frame.status_code) == (200, 200, 200)
        assert await rows(db_engine) == []


async def test_an_answer_from_the_cache_is_marked(
    api_factory: ApiFactory, db_engine: AsyncEngine
) -> None:
    async with api_factory(seed_count=8) as api:
        url = f"/api/v1/products/{api.entries[0].product_id}/similar"
        for _ in range(2):
            response = await api.client.get(url, params={"query": "blue"})
            assert response.status_code == 200, response.text

        assert [cached for _, _, cached in await rows(db_engine)] == [False, True]


async def test_a_refused_search_is_not_logged(
    api_factory: ApiFactory, db_engine: AsyncEngine
) -> None:
    async with api_factory(seed_count=3) as api:
        response = await api.client.post(
            "/api/v1/search/image", files={"file": ("x.jpg", b"not a picture", "image/jpeg")}
        )

        assert response.status_code == 422
        assert await rows(db_engine) == []


async def test_nothing_about_the_person_or_their_search_can_be_stored(
    api_factory: ApiFactory, db_engine: AsyncEngine
) -> None:
    # Шинэ багана нэмэх бол энд зориуд өөрчилж, docs/data-inventory.md-г шинэчилнэ.
    assert set(SearchLog.__table__.columns.keys()) == {
        "id",
        "kind",
        "results",
        "duration_ms",
        "cached",
        "created_at",
    }
    async with api_factory(seed_count=8) as api:
        await search_every_way(api)

        async with db_engine.connect() as connection:
            stored = (await connection.execute(text("SELECT * FROM search_logs"))).all()
        assert "secret" not in str(stored)


async def test_search_still_works_when_the_log_cannot_be_written(
    api_factory: ApiFactory, db_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: SearchLogRepository, **_: object) -> None:
        raise RuntimeError("the table is gone")

    monkeypatch.setattr(SearchLogRepository, "add", broken)
    async with api_factory(seed_count=8) as api:
        response = await api.client.post("/api/v1/search/image", files=upload())

        assert response.status_code == 200, response.text
        assert response.json()["results"]
        assert await rows(db_engine) == []
