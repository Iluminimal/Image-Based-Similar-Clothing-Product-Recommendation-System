"""Барааны зурагтай төстэй биш зургийг баталгаажуулалтгүйгээр хүлээж авахгүй байх шалгалт.

Хиймэл embedder-ийн vector нь зөвхөн pixel-ээс хамаарна. Хамаагүй зургийн хамгийн ойр 5-ын дундаж
~0.1, каталогт яг байгаа зургийнх ~0.25 (нэг нь 1.0). Тиймээс босгыг 0.18 болгоход эхнийх нь
анхааруулга авч, хоёр дахь нь авахгүй.
"""

from pathlib import Path
from typing import Any

import pytest
from httpx import Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from angel.services.admin.photo_check import NEIGHBOURS, judge
from tests.admin.test_admin_products_api import (
    ADMIN,
    PRODUCTS,
    admin_api,
    category_id,
    create,
    fields,
    media_files,
)
from tests.conftest import Api, ApiFactory
from tests.support.catalogue import make_jpeg
from tests.support.commerce import Shopper

UNUSUAL = "urn:angel:problem:unusual-photo"
CHECK_ON: dict[str, Any] = {"photo_check_min_similarity": 0.18, "photo_check_min_catalogue": 5}


def test_judge_averages_only_the_nearest_neighbours() -> None:
    check = judge([0.1, 0.9, 0.8, 0.7, 0.6, 0.5, 0.0], threshold=0.75)

    assert check is not None
    assert check.similarity == pytest.approx((0.9 + 0.8 + 0.7 + 0.6 + 0.5) / 5)
    assert check.unusual


def test_judge_accepts_a_score_on_the_threshold() -> None:
    check = judge([0.75] * NEIGHBOURS, threshold=0.75)

    assert check is not None
    assert not check.unusual


@pytest.mark.parametrize(
    ("similarities", "threshold"),
    [([0.1] * (NEIGHBOURS - 1), 0.7), ([0.1] * NEIGHBOURS, 0.0)],
    ids=["too few neighbours", "switched off"],
)
def test_judge_has_no_opinion_without_enough_to_compare_with(
    similarities: list[float], threshold: float
) -> None:
    assert judge(similarities, threshold) is None


async def audit_data(engine: AsyncEngine, action: str) -> list[dict[str, Any] | None]:
    async with engine.connect() as connection:
        rows = await connection.execute(
            text("SELECT data FROM staff_audit_log WHERE action = :action ORDER BY id"),
            {"action": action},
        )
        return [row.data for row in rows]


async def product_count(api: Api, worker: Shopper) -> int:
    response = await api.client.get(PRODUCTS, headers=worker.auth)
    return int(response.json()["total"])


async def replace_photo(
    api: Api, worker: Shopper, product_id: int, jpeg: bytes, **data: str
) -> Response:
    return await api.client.put(
        f"{PRODUCTS}/{product_id}/image",
        data=data,
        files={"file": ("new.jpg", jpeg, "image/jpeg")},
        headers=worker.auth,
    )


@pytest.mark.integration
@pytest.mark.usefixtures("require_infra")
async def test_an_unlike_photo_is_refused_until_it_is_confirmed(
    api_factory: ApiFactory, db_engine: AsyncEngine, tmp_path: Path
) -> None:
    async with admin_api(api_factory, db_engine, tmp_path, seed_count=12, **CHECK_ON) as (
        api,
        worker,
    ):
        category = await category_id(api, worker)

        refused = await create(api, worker, seed=900, category=category)

        assert refused.status_code == 409, refused.text
        problem = refused.json()
        assert problem["type"] == UNUSUAL
        assert problem["threshold"] == 0.18
        assert -1 <= problem["similarity"] < 0.18
        # Татгалзсан бол юу ч үлдэхгүй: бараа, файл, журналын мөр.
        assert await product_count(api, worker) == 12
        assert media_files(tmp_path) == []
        assert await audit_data(db_engine, "product.create") == []

        confirmed = await create(
            api, worker, seed=900, category=category, form={"confirm_unusual_photo": "true"}
        )

        assert confirmed.status_code == 201, confirmed.text
        assert await product_count(api, worker) == 13
        assert len(media_files(tmp_path)) == 2
        [entry] = await audit_data(db_engine, "product.create")
        assert entry is not None
        assert entry["unusual_photo"] == problem["similarity"]


@pytest.mark.integration
@pytest.mark.usefixtures("require_infra")
async def test_a_photo_like_the_catalogue_needs_no_confirmation_and_is_not_marked(
    api_factory: ApiFactory, db_engine: AsyncEngine, tmp_path: Path
) -> None:
    async with admin_api(api_factory, db_engine, tmp_path, seed_count=12, **CHECK_ON) as (
        api,
        worker,
    ):
        # Каталогийн барааны яг тэр зураг (seed 3).
        created = await create(api, worker, seed=3)

        assert created.status_code == 201, created.text
        [entry] = await audit_data(db_engine, "product.create")
        assert entry is not None
        assert "unusual_photo" not in entry


@pytest.mark.integration
@pytest.mark.usefixtures("require_infra")
@pytest.mark.parametrize(
    "limits",
    [
        {"photo_check_min_similarity": 0.18, "photo_check_min_catalogue": 13},
        {"photo_check_min_similarity": 0.0, "photo_check_min_catalogue": 5},
    ],
    ids=["catalogue too small", "switched off"],
)
async def test_the_check_stays_out_of_the_way_when_it_cannot_judge(
    api_factory: ApiFactory,
    db_engine: AsyncEngine,
    tmp_path: Path,
    limits: dict[str, Any],
) -> None:
    async with admin_api(api_factory, db_engine, tmp_path, seed_count=12, **limits) as (
        api,
        worker,
    ):
        created = await create(api, worker, seed=900)

        assert created.status_code == 201, created.text


@pytest.mark.integration
@pytest.mark.usefixtures("require_infra")
async def test_replacing_a_photo_is_checked_the_same_way(
    api_factory: ApiFactory, db_engine: AsyncEngine, tmp_path: Path
) -> None:
    async with admin_api(api_factory, db_engine, tmp_path, seed_count=12, **CHECK_ON) as (
        api,
        worker,
    ):
        category = await category_id(api, worker)
        made = await api.client.post(
            PRODUCTS,
            data=fields(category),
            files={"file": ("shirt.jpg", make_jpeg(3), "image/jpeg")},
            headers=worker.auth,
        )
        assert made.status_code == 201, made.text
        product = made.json()
        files = media_files(tmp_path)

        refused = await replace_photo(api, worker, product["id"], make_jpeg(901))

        assert refused.status_code == 409, refused.text
        assert refused.json()["type"] == UNUSUAL
        assert media_files(tmp_path) == files
        unchanged = await api.client.get(f"{ADMIN}/products/{product['id']}", headers=worker.auth)
        assert unchanged.json()["image"] == product["image"]
        assert await audit_data(db_engine, "product.image") == []

        confirmed = await replace_photo(
            api, worker, product["id"], make_jpeg(901), confirm_unusual_photo="true"
        )

        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["image"] != product["image"]
        [entry] = await audit_data(db_engine, "product.image")
        assert entry is not None
        assert entry["unusual_photo"] < 0.18
