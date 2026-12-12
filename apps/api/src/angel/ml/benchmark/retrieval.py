"""Embedding-ийн чанарыг хэмжих: exact хайлт, mAP, P@K, nDCG, paired bootstrap.

`scripts/evaluate_map.py` (DB дахь FashionCLIP) болон `scripts/benchmark_models.py` (олон загвар)
хоёул ашиглана. Query болгож каталогийн нэг барааг авна. Хайлт түүнд хамгийн ойр бараануудыг буцаана
(өөрийг нь оруулахгүй). Label нь ижил бол *relevant* гэж үзнэ. Label-ийг гурван түвшинд авна
(`LEVELS`).
"""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from angel.ml import metrics

LEVELS = ("category", "colour", "strict")
RELEVANCE = {
    "category": "same article type",
    "colour": "same article type and base colour",
    "strict": "same article type, base colour and gender",
}

# Query бүрийн оноогоор гаргаж, bootstrap-д хэрэглэж болох metric-үүд.
METRICS = ("mAP", "P", "nDCG", "hit_rate", "recall")

Codes = dict[str, NDArray[np.int64]]
PerK = dict[str, dict[str, float | int]]
Results = dict[str, PerK]


def build_codes(
    article_types: Sequence[str | None],
    colours: Sequence[str | None],
    genders: Sequence[str | None],
) -> Codes:
    """Түвшин бүрийн label-ийг бүхэл тоо код болгоно (`metrics.encode_labels`)."""
    return {
        "category": metrics.encode_labels(article_types),
        "colour": metrics.encode_labels(article_types, colours),
        "strict": metrics.encode_labels(article_types, colours, genders),
    }


def exact_search(
    embeddings: NDArray[np.float32],
    vectors: NDArray[np.float32],
    k: int,
    *,
    exclude: NDArray[np.int64] | None = None,
    batch: int = 1000,
) -> NDArray[np.int64]:
    """`vectors`-ийн мөр бүрт хамгийн ойр k бүтээгдэхүүний мөр (cosine, хамгийн ойр нь эхэнд).

    `exclude[i]` өгвөл тэр бүтээгдэхүүнийг i-р query-ийн үр дүнд оруулахгүй (query өөрөө каталогийн
    бараа үед). Бүх vector L2-normalize хийгдсэн тул cosine нь dot product."""
    ranked = np.empty((len(vectors), k), dtype=np.int64)
    for start in range(0, len(vectors), batch):
        similarity = vectors[start : start + batch] @ embeddings.T
        if exclude is not None:
            rows = exclude[start : start + batch]
            similarity[np.arange(len(rows)), rows] = -np.inf
        top = np.argpartition(-similarity, k, axis=1)[:, :k]
        order = np.argsort(-np.take_along_axis(similarity, top, axis=1), axis=1)
        ranked[start : start + batch] = np.take_along_axis(top, order, axis=1)
    return ranked


def exact_neighbours(
    embeddings: NDArray[np.float32], queries: NDArray[np.int64], k: int, batch: int = 1000
) -> NDArray[np.int64]:
    """Query мөр бүрт хамгийн ойр k бүтээгдэхүүний мөр (cosine), өөрийг нь оруулахгүй."""
    return exact_search(embeddings, embeddings[queries], k, exclude=queries, batch=batch)


def random_neighbours(
    size: int, queries: NDArray[np.int64], k: int, seed: int
) -> NDArray[np.int64]:
    """Baseline: санамсаргүй сонгосон k бүтээгдэхүүн (query-г хэзээ ч оруулахгүй)."""
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, size - 1, size=(len(queries), k))
    return np.where(draws >= queries[:, None], draws + 1, draws)


def metric_scores(
    relevance: metrics.Relevance, total: metrics.Counts, k: int, metric: str
) -> metrics.Scores:
    """`METRICS`-ийн нэгийн query бүрийн оноо (relevant байхгүй query-д nan)."""
    if metric == "mAP":
        return metrics.average_precision(relevance, total, k)
    if metric == "P":
        return metrics.precision_at_k(relevance, total, k)
    if metric == "nDCG":
        return metrics.ndcg_at_k(relevance, total, k)
    if metric == "hit_rate":
        return metrics.hit_rate_at_k(relevance, total, k)
    if metric == "recall":
        return metrics.recall_at_k(relevance, total, k)
    raise ValueError(f"unknown metric {metric!r}; choose from {METRICS}")


def score_relevance(relevance: metrics.Relevance, total: metrics.Counts, ks: list[int]) -> PerK:
    """Relevance matrix-аас K бүрийн бүх metric-ийн дундаж."""
    per_k: PerK = {}
    for k in ks:
        average, skipped = metrics.mean_valid(metrics.average_precision(relevance, total, k))
        row: dict[str, float | int] = {
            "mAP": average,
            "mAP_retrieved_norm": metrics.mean_valid(
                metrics.average_precision(relevance, total, k, normalise="retrieved")
            )[0],
        }
        for metric in METRICS[1:]:
            row[metric] = metrics.mean_valid(metric_scores(relevance, total, k, metric))[0]
        row["queries_scored"] = int(len(total) - skipped)
        row["queries_skipped"] = skipped
        per_k[str(k)] = row
    return per_k


def _level_relevance(
    codes: Codes, queries: NDArray[np.int64], ranked: NDArray[np.int64], level: str
) -> tuple[metrics.Relevance, metrics.Counts]:
    total = metrics.relevant_counts(codes[level])[queries]
    return metrics.relevance_at_ranks(codes[level], queries, ranked), total


def score(
    codes: Codes, queries: NDArray[np.int64], ranked: NDArray[np.int64], ks: list[int]
) -> Results:
    """Relevance түвшин бүрийн, K бүрийн бүх metric."""
    return {
        level: score_relevance(*_level_relevance(codes, queries, ranked, level), ks)
        for level in LEVELS
    }


def per_query(
    codes: Codes,
    queries: NDArray[np.int64],
    ranked: NDArray[np.int64],
    level: str,
    k: int,
    metric: str = "mAP",
) -> metrics.Scores:
    """Query бүрийн оноо (relevant байхгүй query-д nan): bootstrap-д хэрэгтэй."""
    return metric_scores(*_level_relevance(codes, queries, ranked, level), k, metric)


def per_query_ap(
    codes: Codes, queries: NDArray[np.int64], ranked: NDArray[np.int64], level: str, k: int
) -> metrics.Scores:
    """Query бүрийн AP@K (relevant байхгүй query-д nan)."""
    return per_query(codes, queries, ranked, level, k, "mAP")


def paired_bootstrap(
    baseline: metrics.Scores,
    other: metrics.Scores,
    *,
    resamples: int = 2000,
    seed: int = 0,
) -> dict[str, float]:
    """`other - baseline`-ийн дундаж зөрүү ба 95%-ийн итгэлийн завсар (paired bootstrap).

    Хоёр загварыг ИЖИЛ query дээр хэмжсэн тул query бүрийн зөрүүг дахин түүвэрлэнэ. Завсар 0-г
    агуулахгүй бол зөрүү санамсаргүй биш гэж үзнэ. Аль нэгд оноогүй (nan) query-г хасна."""
    if baseline.shape != other.shape:
        raise ValueError("both score arrays must cover the same queries")
    valid = ~(np.isnan(baseline) | np.isnan(other))
    difference = (other - baseline)[valid]
    if len(difference) == 0:
        return {"mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "n": 0}
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(difference), size=(resamples, len(difference)))
    means = difference[draws].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return {
        "mean": float(difference.mean()),
        "ci_low": float(low),
        "ci_high": float(high),
        "n": len(difference),
    }
