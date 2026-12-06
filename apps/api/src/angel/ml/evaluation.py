"""Recall болон latency script-үүдийн нийтлэг туслах функцууд."""

import io
import random
import time
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from angel.models import Product
from angel.repositories.catalog.products import SearchFilters


async def sample_products(engine: AsyncEngine, n: int, seed: int) -> list[tuple[int, int]]:
    """Каталогоос `(id, source_id)`-ийн давтагдах (seed-тэй) санамсаргүй түүвэр."""
    async with engine.connect() as connection:
        rows = (
            await connection.execute(
                select(Product.id, Product.source_id).where(Product.source_id.is_not(None))
            )
        ).all()
    rng = random.Random(seed)  # noqa: S311 - түүвэрлэлт, аюулгүй байдалд биш
    pairs = [(i, s) for i, s in rows if s is not None]
    return rng.sample(pairs, min(n, len(pairs)))


async def exact_top_k(
    session: AsyncSession,
    embedding: NDArray[np.float32],
    k: int,
    filters: SearchFilters | None = None,
) -> list[int]:
    """Жинхэнэ хариу (ground truth): HNSW-гүй, бүх мөрийг шалгаж яг зайг бодно."""
    await session.execute(text("SELECT set_config('enable_indexscan', 'off', true)"))
    distance = Product.embedding.cosine_distance(embedding)
    statement = (
        select(Product.id)
        .where(*(filters or SearchFilters()).clauses())
        .order_by(distance)
        .limit(k)
    )
    return [row[0] for row in (await session.execute(statement)).all()]


def make_upload(path: Path, longest_side: int | None) -> bytes:
    """Browser-ийн илгээдэг шиг JPEG bytes: эх зураг, эсвэл утасных шиг жижигрүүлсэн хуулбар."""
    if longest_side is None:
        return path.read_bytes()
    with Image.open(path) as image:
        image.thumbnail((longest_side, longest_side))
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="JPEG", quality=85)
        return buffer.getvalue()


def ms_since(start: float) -> float:
    return (time.perf_counter() - start) * 1000


def percentiles(values_ms: Sequence[float]) -> dict[str, float]:
    array = np.asarray(values_ms, dtype=np.float64)
    return {
        "p50": float(np.percentile(array, 50)),
        "p95": float(np.percentile(array, 95)),
        "p99": float(np.percentile(array, 99)),
        "max": float(array.max()),
        "mean": float(array.mean()),
    }


def format_percentiles(label: str, values_ms: Sequence[float]) -> str:
    p = percentiles(values_ms)
    return (
        f"{label:<34} p50 {p['p50']:7.1f}  p95 {p['p95']:7.1f}  p99 {p['p99']:7.1f}  "
        f"max {p['max']:7.1f} ms  (n={len(values_ms)})"
    )
