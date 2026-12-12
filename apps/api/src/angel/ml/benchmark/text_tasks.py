"""Текст хэсэгтэй загварын гурван ажил: текстээр хайх, үгээр тодруулах, ангилал таних (zero-shot).

Апп-д эдгээр нь `search_by_text`, `_refine` (`combine_vectors`), `ZeroShotCategoryClassifier`. Энд
апп-тай ижил оролт өгнө: query parser-ийн гаргадаг англи label ("blue shirts"), `combine_vectors`,
"a photo of {label}" prompt. Шүүлтүүр хэрэглэхгүй: загварын өөрийн ойлголтыг хэмжинэ.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from angel.ml import metrics
from angel.ml.benchmark.retrieval import exact_search
from angel.ml.classifier import PROMPT_TEMPLATE
from angel.ml.embeddings import combine_vectors

# --- текстээр хайх ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TextQueries:
    texts: list[str]
    codes: NDArray[np.int64]  # query бүрийн label код; бүтээгдэхүүний кодтой таарвал relevant


def query_text(article_type: str, colour: str | None = None, gender: str | None = None) -> str:
    """Апп-ын `embedding_text` шиг англи label-ууд: "blue shirts men"."""
    return " ".join(part for part in (colour, article_type, gender) if part).lower()


def label_queries(
    codes: NDArray[np.int64], texts_by_row: Sequence[str], min_products: int
) -> TextQueries:
    """`min_products`-аас доошгүй бараатай label код бүрт нэг query (кодын эхний барааны текст)."""
    labelled = codes >= 0
    sizes = np.bincount(codes[labelled])
    first: dict[int, int] = {}
    for row in np.flatnonzero(labelled):
        first.setdefault(int(codes[row]), int(row))
    chosen = sorted(code for code, row in first.items() if sizes[code] >= min_products)
    return TextQueries(
        texts=[texts_by_row[first[code]] for code in chosen],
        codes=np.asarray(chosen, dtype=np.int64),
    )


def code_relevance(
    product_codes: NDArray[np.int64], query_codes: NDArray[np.int64], ranked: NDArray[np.int64]
) -> tuple[metrics.Relevance, metrics.Counts]:
    """Буцсан бараа query-ийн кодтой таарах эсэх, мөн каталогт тэр кодтой хэдэн бараа байгаа."""
    labelled = product_codes >= 0
    counts = np.bincount(product_codes[labelled], minlength=int(query_codes.max()) + 1)
    relevance: metrics.Relevance = product_codes[ranked] == query_codes[:, None]
    return relevance, counts[query_codes].astype(np.int64)


# --- үгээр тодруулах ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RefineQueries:
    rows: NDArray[np.int64]  # query бараа
    targets: NDArray[np.int64]  # хүссэн өнгө: `palette`-ийн индекс
    palette: list[str]


def colour_palette(colours: Sequence[str | None], size: int) -> list[str]:
    """Каталогт хамгийн олон бараатай `size` өнгө."""
    counts = Counter(colour for colour in colours if colour)
    return [colour for colour, _ in counts.most_common(size)]


def refine_queries(
    article_types: Sequence[str],
    colours: Sequence[str | None],
    palette: list[str],
    *,
    n: int,
    min_target: int,
    seed: int,
) -> RefineQueries:
    """Бараа + өөр өнгө: хэрэглэгч цагаан футболкны зургийг "blue" гэж тодруулсан мэт.

    Өнгө нь `palette`-д багтдаг бараанаас санамсаргүй `n`-ийг авна. Тус бүрд өөрийн өнгөнөөс өөр,
    ижил төрөлд нь каталогт `min_target`-аас доошгүй бараатай өнгийг санамсаргүй сонгоно."""
    rng = np.random.default_rng(seed)
    index = {colour: i for i, colour in enumerate(palette)}
    pairs = Counter((t, c) for t, c in zip(article_types, colours, strict=True) if c in index)
    candidates: list[tuple[int, list[int]]] = []
    for row, (article_type, colour) in enumerate(zip(article_types, colours, strict=True)):
        if colour not in index:
            continue
        options = [
            index[other]
            for other in palette
            if other != colour and pairs[(article_type, other)] >= min_target
        ]
        if options:
            candidates.append((row, options))
    picked = sorted(rng.choice(len(candidates), min(n, len(candidates)), replace=False))
    rows = np.asarray([candidates[i][0] for i in picked], dtype=np.int64)
    targets = np.asarray([rng.choice(candidates[i][1]) for i in picked], dtype=np.int64)
    return RefineQueries(rows=rows, targets=targets, palette=palette)


def refine_search(
    embeddings: NDArray[np.float32],
    colour_vectors: NDArray[np.float32],
    queries: RefineQueries,
    weight: float,
    k: int,
) -> NDArray[np.int64]:
    """Апп-ын `combine_vectors`-оор зураг, өнгөний үгийг нийлүүлээд хайна (query бараа орохгүй)."""
    vectors = np.stack(
        [
            combine_vectors(embeddings[row], colour_vectors[target], weight)
            for row, target in zip(queries.rows, queries.targets, strict=True)
        ]
    )
    return exact_search(embeddings, vectors, k, exclude=queries.rows)


def refine_relevance(
    article_types: Sequence[str],
    colours: Sequence[str | None],
    queries: RefineQueries,
    ranked: NDArray[np.int64],
) -> dict[str, tuple[metrics.Relevance, metrics.Counts]]:
    """Гурван шалгуур: `both` = ижил төрөл, хүссэн өнгө (зорилго); `type` = төрлөө хадгалсан;
    `colour` = хүссэн өнгөтэй."""
    type_codes = metrics.encode_labels(article_types)
    index = {colour: i for i, colour in enumerate(queries.palette)}
    colour_codes = np.asarray([index.get(c, -1) if c else -1 for c in colours], dtype=np.int64)
    query_types = type_codes[queries.rows]
    same_type = type_codes[ranked] == query_types[:, None]
    wanted = colour_codes[ranked] == queries.targets[:, None]
    pair_counts = Counter(zip(type_codes.tolist(), colour_codes.tolist(), strict=True))
    type_counts = np.bincount(type_codes[type_codes >= 0])
    colour_counts = np.bincount(colour_codes[colour_codes >= 0], minlength=len(queries.palette))
    both_total = np.asarray(
        [pair_counts[(int(t), int(c))] for t, c in zip(query_types, queries.targets, strict=True)],
        dtype=np.int64,
    )
    return {
        "both": (same_type & wanted, both_total),
        "type": (same_type, type_counts[query_types] - 1),
        "colour": (wanted, colour_counts[queries.targets].astype(np.int64)),
    }


# --- ангилал таних -----------------------------------------------------------------------------


def zero_shot_labels(article_types: Sequence[str]) -> list[str]:
    """Апп шиг article type бүрд нэг label, бараа олонтой нь эхэнд (нэр давхардахгүй)."""
    return [name for name, _ in Counter(article_types).most_common()]


def zero_shot_prompts(labels: Sequence[str]) -> list[str]:
    return [PROMPT_TEMPLATE.format(label=label.lower()) for label in labels]


def zero_shot_predictions(
    image_embeddings: NDArray[np.float32], label_vectors: NDArray[np.float32], top: int
) -> NDArray[np.int64]:
    """Зураг бүрийн хамгийн ойр `top` label (cosine; softmax нь дарааллыг өөрчлөхгүй)."""
    return exact_search(label_vectors, image_embeddings, top)


def zero_shot_accuracy(
    predicted: NDArray[np.int64], allowed: NDArray[np.bool_], classes: NDArray[np.int64]
) -> tuple[dict[str, float | int], NDArray[np.float64]]:
    """Top-1, top-3 нарийвчлал ба ангилал бүрийн top-1-ийн дундаж (macro).

    `allowed[i, j]` = j label i зурагт зөв (Fashionpedia-д нэг ангилалд хэд хэдэн label зөв байж
    болно). `classes[i]` = i зургийн жинхэнэ ангилал (macro-д бүлэглэнэ). Мөн зураг бүрийн top-1
    (0/1)-ийг bootstrap-д буцаана."""
    hits = np.take_along_axis(allowed, predicted, axis=1)
    top1 = hits[:, 0].astype(np.float64)
    per_class = [float(top1[classes == c].mean()) for c in np.unique(classes)]
    return {
        "top1": float(top1.mean()),
        "top3": float(hits[:, :3].any(axis=1).mean()),
        "macro_top1": float(np.mean(per_class)),
        "classes": len(per_class),
        "images": len(top1),
    }, top1
