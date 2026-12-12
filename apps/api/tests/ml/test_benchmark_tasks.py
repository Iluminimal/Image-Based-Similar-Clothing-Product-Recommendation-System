"""Загваруудыг апп-ын бусад ажлаар (текстээр хайх, тодруулах, ангилал таних, бодит зураг) харьцуулах
кодын тест: жинхэнэ загваргүй, гараар бодсон жижиг жишээнүүд."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import torch
from numpy.typing import NDArray
from PIL import Image

from angel.ml.benchmark.encoders import build_encoder, text_encoder
from angel.ml.benchmark.fashionpedia import (
    CATEGORY_GROUPS,
    crop_array,
    group_matrix,
    group_relevance,
    select_crops,
)
from angel.ml.benchmark.report import render_latex, render_markdown
from angel.ml.benchmark.retrieval import (
    METRICS,
    build_codes,
    exact_search,
    metric_scores,
    per_query,
    score,
)
from angel.ml.benchmark.text_tasks import (
    RefineQueries,
    code_relevance,
    colour_palette,
    label_queries,
    query_text,
    refine_queries,
    refine_relevance,
    refine_search,
    zero_shot_accuracy,
    zero_shot_labels,
    zero_shot_predictions,
    zero_shot_prompts,
)
from angel.ml.embeddings import combine_vectors
from angel.ml.localizer import Box


def unit(rows: list[list[float]]) -> NDArray[np.float32]:
    matrix = np.asarray(rows, dtype=np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


# --- combine_vectors (апп-ын "Үгээр тодруулах") --------------------------------------------------


def test_combine_vectors_moves_the_photo_towards_the_text() -> None:
    image, text = np.array([1, 0], np.float32), np.array([0, 1], np.float32)

    assert combine_vectors(image, text, 0.5) == pytest.approx([2**-0.5, 2**-0.5])
    assert combine_vectors(image, text, 0.0) == pytest.approx(image)


def test_combine_vectors_keeps_the_photo_when_the_two_cancel_out() -> None:
    image = np.array([1, 0], np.float32)

    assert combine_vectors(image, -image, 0.5) is image


# --- retrieval ---------------------------------------------------------------------------------


def test_exact_search_takes_outside_queries_and_can_exclude_a_product() -> None:
    embeddings = unit([[1, 0], [0.9, 0.1], [0, 1]])
    vectors = unit([[1, 0.05]])

    assert exact_search(embeddings, vectors, 2).tolist() == [[0, 1]]
    assert exact_search(embeddings, vectors, 2, exclude=np.array([0])).tolist() == [[1, 2]]


def test_per_query_scores_average_to_the_score_for_every_metric() -> None:
    codes = build_codes(["A", "A", "B", "B", "A"], ["x"] * 5, ["m"] * 5)
    queries = np.arange(5, dtype=np.int64)
    ranked = np.array([[1, 2], [4, 3], [0, 3], [2, 0], [0, 1]], dtype=np.int64)

    results = score(codes, queries, ranked, [2])["category"]["2"]

    for metric in METRICS:
        scores = per_query(codes, queries, ranked, "category", 2, metric)
        assert np.nanmean(scores) == pytest.approx(results[metric])


def test_unknown_metrics_are_rejected() -> None:
    with pytest.raises(ValueError, match="unknown metric"):
        metric_scores(np.ones((1, 1), np.bool_), np.ones(1, np.int64), 1, "F1")


# --- текстээр хайх -------------------------------------------------------------------------------


def test_query_text_joins_the_labels_like_the_app() -> None:
    assert query_text("Shirts", "Blue", "Men") == "blue shirts men"
    assert query_text("Tshirts") == "tshirts"
    assert query_text("Casual Shoes", None, "Women") == "casual shoes women"


def test_label_queries_keep_only_codes_with_enough_products() -> None:
    codes = np.array([0, 0, 1, 0, 1, -6], dtype=np.int64)
    texts = ["a", "a", "b", "a", "b", "missing"]

    both = label_queries(codes, texts, 2)
    large = label_queries(codes, texts, 3)

    assert both.texts == ["a", "b"]
    assert both.codes.tolist() == [0, 1]
    assert large.texts == ["a"]


def test_code_relevance_counts_every_product_with_the_code() -> None:
    product_codes = np.array([0, 1, 0, 2, -5], dtype=np.int64)

    relevance, total = code_relevance(
        product_codes, np.array([0, 2], dtype=np.int64), np.array([[0, 1], [3, 0]])
    )

    assert relevance.tolist() == [[True, False], [True, False]]
    assert total.tolist() == [2, 1]


# --- үгээр тодруулах ----------------------------------------------------------------------------


def test_refine_queries_ask_for_another_colour_that_the_type_has() -> None:
    types = ["Shirts"] * 4 + ["Jeans"] * 2
    colours: list[str | None] = ["White", "Blue", "Blue", "Red", "Blue", "Blue"]
    palette = colour_palette(colours, 3)

    queries = refine_queries(types, colours, palette, n=10, min_target=1, seed=0)

    assert palette == ["Blue", "White", "Red"]
    assert queries.rows.tolist() == [0, 1, 2, 3]  # Jeans нь ганц өнгөтэй: өөр өнгө хүсэх боломжгүй
    for row, target in zip(queries.rows, queries.targets, strict=True):
        assert palette[target] != colours[row]
        assert palette[target] in {c for t, c in zip(types, colours, strict=True) if t == "Shirts"}


def test_refine_search_combines_like_the_app_and_skips_the_query() -> None:
    embeddings = unit([[1, 0, 0], [0.7, 0.7, 0], [0, 0.7, 0.7], [0.2, 0.9, 0.1]])
    colours = unit([[0, 1, 0]])
    queries = RefineQueries(np.array([0]), np.array([0]), ["Blue"])

    found = refine_search(embeddings, colours, queries, 0.65, 3)

    combined = combine_vectors(embeddings[0], colours[0], 0.65)
    expected = exact_search(embeddings, combined[None, :], 3, exclude=np.array([0]))
    assert found.tolist() == expected.tolist()
    assert 0 not in found[0]


def test_refine_relevance_scores_the_type_and_the_colour() -> None:
    types = ["Shirts", "Shirts", "Shirts", "Jeans"]
    colours: list[str | None] = ["White", "Blue", "Red", "Blue"]
    queries = RefineQueries(np.array([0]), np.array([0]), ["Blue", "White", "Red"])

    criteria = refine_relevance(types, colours, queries, np.array([[1, 3, 2]]))

    assert criteria["both"][0].tolist() == [[True, False, False]]
    assert criteria["both"][1].tolist() == [1]
    assert criteria["type"][0].tolist() == [[True, False, True]]
    assert criteria["type"][1].tolist() == [2]  # query-ээс бусад цамц
    assert criteria["colour"][0].tolist() == [[True, True, False]]
    assert criteria["colour"][1].tolist() == [2]


# --- ангилал таних -------------------------------------------------------------------------------


def test_zero_shot_uses_one_label_per_article_type_and_the_app_prompt() -> None:
    labels = zero_shot_labels(["Watches", "Tshirts", "Tshirts"])

    assert labels == ["Tshirts", "Watches"]  # олон бараатай нь эхэнд
    assert zero_shot_prompts(labels) == ["a photo of tshirts", "a photo of watches"]


def test_zero_shot_predictions_rank_labels_by_cosine() -> None:
    labels = unit([[1, 0], [0, 1], [0.7, 0.7]])

    assert zero_shot_predictions(unit([[1, 0.1]]), labels, 2).tolist() == [[0, 2]]


def test_zero_shot_accuracy_reports_top1_top3_and_the_class_average() -> None:
    predicted = np.array([[0, 1, 2], [1, 0, 2], [2, 1, 0], [1, 2, 0]], dtype=np.int64)
    classes = np.array([0, 0, 1, 2], dtype=np.int64)
    allowed = np.eye(3, dtype=np.bool_)[classes]

    result, top1 = zero_shot_accuracy(predicted, allowed, classes)

    assert top1.tolist() == [1.0, 0.0, 0.0, 0.0]
    assert result["top1"] == pytest.approx(0.25)
    assert result["top3"] == pytest.approx(1.0)
    assert result["macro_top1"] == pytest.approx((0.5 + 0 + 0) / 3)
    assert result["classes"] == 3


# --- бодит зураг (Fashionpedia) -----------------------------------------------------------------


@pytest.fixture
def annotations(tmp_path: Path) -> Path:
    data = {
        "images": [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 200, "license": 0}],
        "categories": [
            {"id": 0, "name": "shirt, blouse"},
            {"id": 12, "name": "cape"},
            {"id": 23, "name": "shoe"},
        ],
        "annotations": [
            {"id": 1, "image_id": 1, "category_id": 0, "bbox": [10, 20, 50, 100], "iscrowd": 0},
            {"id": 2, "image_id": 1, "category_id": 12, "bbox": [0, 0, 50, 50], "iscrowd": 0},
            {"id": 3, "image_id": 1, "category_id": 23, "bbox": [0, 0, 5, 5], "iscrowd": 0},
            {"id": 4, "image_id": 1, "category_id": 23, "bbox": [50, 150, 40, 40], "iscrowd": 0},
            {"id": 5, "image_id": 1, "category_id": 0, "bbox": [0, 0, 30, 30], "iscrowd": 0},
        ],
    }
    path = tmp_path / "annotations.json"
    path.write_text(json.dumps(data))
    return path


def test_select_crops_keeps_large_boxes_of_mapped_categories(annotations: Path) -> None:
    crops = select_crops(annotations, min_area=0.01, per_category=10, min_crops=1, seed=0)

    assert [c.category for c in crops] == ["shirt, blouse", "shirt, blouse", "shoe"]  # cape, жижиг
    assert crops[0].box == Box(0.1, 0.1, 0.6, 0.6)
    assert crops[0].file == "a.jpg"


def test_select_crops_caps_each_category_and_drops_small_ones(annotations: Path) -> None:
    crops = select_crops(annotations, min_area=0.01, per_category=1, min_crops=2, seed=0)

    assert [c.category for c in crops] == ["shirt, blouse"]


def test_crop_array_cuts_the_padded_box(tmp_path: Path) -> None:
    image = Image.new("RGB", (100, 200), (255, 0, 0))
    image.paste((0, 0, 255), (10, 20, 60, 120))
    image.save(tmp_path / "a.jpg", quality=95)
    crops = select_crops(
        _single_box(tmp_path, [10, 20, 50, 100]), min_area=0.0, per_category=5, min_crops=1, seed=0
    )

    array = crop_array(tmp_path, crops[0], padding=0.05, mode="pad")

    assert array.shape == (224, 224, 3)
    assert array.dtype == np.uint8
    centre = array[112, 112].astype(int)
    assert centre[2] > 200  # голдоо цэнхэр хайрцаг
    assert centre[0] < 60


def _single_box(folder: Path, bbox: list[int]) -> Path:
    path = folder / "one.json"
    path.write_text(
        json.dumps(
            {
                "images": [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 200}],
                "categories": [{"id": 0, "name": "shirt, blouse"}],
                "annotations": [{"id": 1, "image_id": 1, "category_id": 0, "bbox": bbox}],
            }
        )
    )
    return path


def test_group_relevance_uses_the_category_groups() -> None:
    matrix = group_matrix(["shirt, blouse", "shoe"], ["Shirts", "Tops", "Heels", "Watches"])
    product_types = np.array([0, 1, 2, 3, 0], dtype=np.int64)

    relevance, total = group_relevance(
        np.array([0, 1], dtype=np.int64), matrix, product_types, np.array([[1, 2], [2, 3]])
    )

    assert matrix.tolist() == [[True, True, False, False], [False, False, True, False]]
    assert relevance.tolist() == [[True, False], [True, False]]
    assert total.tolist() == [3, 1]


def test_every_mapped_category_names_catalogue_article_types() -> None:
    assert "cape" not in CATEGORY_GROUPS
    assert "leg warmer" not in CATEGORY_GROUPS
    assert all(types and all(t.strip() == t for t in types) for types in CATEGORY_GROUPS.values())


# --- encoders, report ----------------------------------------------------------------------------


def test_only_clip_style_encoders_have_a_text_tower() -> None:
    cpu = torch.device("cpu")
    assert text_encoder(build_encoder("resnet50-imagenet", cpu)) is None
    for name in ("clip-laion2b", "marqo-fashion-siglip"):
        assert text_encoder(build_encoder(name, cpu)) is not None
    fashion_clip = build_encoder("fashion-clip", cpu)
    assert text_encoder(fashion_clip) is not None
    fashion_clip.close()


def _full_report() -> dict[str, Any]:
    def per_k(value: float) -> dict[str, dict[str, float]]:
        row = {"mAP": value, "P": value, "recall": 0.1, "hit_rate": 0.9, "nDCG": value}
        return {"10": dict(row)}

    def levels(value: float) -> dict[str, dict[str, dict[str, float]]]:
        return {lv: per_k(value) for lv in ("category", "colour", "strict")}

    refine = {
        f"{w:g}": {c: {"P": 0.3, "hit_rate": 0.8, "mAP": 0.2} for c in ("both", "type", "colour")}
        for w in (0.0, 0.65)
    }
    significant = {"mean": 0.1, "ci_low": 0.05, "ci_high": 0.15, "n": 100}
    cost = {
        "load_s": 2.0,
        "text_params_m": 63.2,
        "hnsw_vector_index": True,
        "cpu_latency": {"1": {"per_image_ms": 40.0}},
        "text_latency": {"mps": {"p50_ms": 13.0}, "cpu": {"p50_ms": 18.0}},
    }
    return {
        "config": {
            "reference": "a",
            "queries": 100,
            "catalogue_size": 500,
            "device": "mps",
            "text_queries": {"category": 5, "colour": 7, "strict": 9},
            "refine": {"weights": [0.0, 0.65], "app_weight": 0.65, "queries": 50},
            "zero_shot": {"labels": 4, "prompt": "a photo of {label}"},
        },
        "models": {
            "a": {
                "dimension": 512,
                "vision_params_m": 87.5,
                "catalogue_embeddings_mb": 1.0,
                "latency": {"1": {"per_image_ms": 20.0}, "32": {"per_image_ms": 8.0}},
                "metrics": levels(0.5),
                "text": levels(0.6),
                "refine": refine,
                "zero_shot": {"top1": 0.7, "top3": 0.9, "macro_top1": 0.6},
                "cost": cost,
            },
            "b": {
                "dimension": 2048,
                "vision_params_m": 23.5,
                "catalogue_embeddings_mb": 4.0,
                "latency": {"1": {"per_image_ms": 30.0}, "32": {"per_image_ms": 13.0}},
                "metrics": levels(0.4),
                "cost": {
                    **cost,
                    "text_params_m": None,
                    "hnsw_vector_index": False,
                    "text_latency": {},
                },
            },
        },
        "random_baseline": levels(0.02),
        "significance": {"b": {"category": significant}},
        "tests": {"image": {"b": {"category/P": significant}}},
    }


def test_report_renders_every_task_and_marks_models_without_text() -> None:
    markdown = render_markdown(_full_report(), 10)

    for title in (
        "Image search (catalogue",
        "Text search",
        "Refine with a colour word",
        "Refine at the app weight",
        "Zero-shot category",
        "Cost",
    ):
        assert f"### {title}" in markdown
    text_row = next(
        line
        for line in markdown.split("### Text search")[1].splitlines()
        if line.startswith("| b |")
    )
    assert text_row.count("n/a") == 6
    assert "| halfvec |" in markdown
    assert "0.400*" in markdown  # P@10 category-ийн зөрүү бодитой


def test_latex_has_one_tabular_per_task() -> None:
    latex = render_latex(_full_report(), 10)

    assert latex.count(r"\begin{tabular}") == latex.count(r"\end{tabular}") == 7
    assert "% Cost" in latex
    assert "n/a" not in latex  # LaTeX-д "--"
