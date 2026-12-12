"""Загваруудыг бодит гэрэл зураг дээр харьцуулна: Fashionpedia (val 2020) зургийн хувцас бүрийг
bbox-оор нь тайрч каталогоос хайна, мөн тэр тайрмалын ангиллыг zero-shot-оор таана.

    cd apps/api && uv run --group bench python ../../scripts/benchmark_real_photos.py \\
        --out ../../docs/perf/real-photos.json

Fashionpedia-г урьдчилан татна (зураг ~240 MB, gitignored `data/`-д):
    mkdir -p data/fashionpedia && cd data/fashionpedia
    curl -LO https://s3.amazonaws.com/ifashionist-dataset/annotations/instances_attributes_val2020.json
    curl -LO https://s3.amazonaws.com/ifashionist-dataset/images/val_test2020.zip
    unzip -q val_test2020.zip

Тайрмал бүр нэг query. Үр дүнгийн барааны article type тайрмалын Fashionpedia ангиллын бүлэгт
(`CATEGORY_GROUPS`) багтвал relevant. Каталогийн embedding нь `benchmark_models.py`-гийн кэш.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import torch

from angel.core.config import get_settings
from angel.ingestion.cleaning import load_catalog
from angel.ml.benchmark.encoders import ENCODERS, build_encoder, text_encoder
from angel.ml.benchmark.fashionpedia import (
    CATEGORY_GROUPS,
    crop_array,
    group_matrix,
    group_relevance,
    select_crops,
)
from angel.ml.benchmark.report import NA, Table, latex_table, markdown_table
from angel.ml.benchmark.retrieval import (
    exact_search,
    metric_scores,
    paired_bootstrap,
    score_relevance,
)
from angel.ml.benchmark.runner import embed_catalogue
from angel.ml.benchmark.text_tasks import (
    zero_shot_accuracy,
    zero_shot_labels,
    zero_shot_predictions,
    zero_shot_prompts,
)
from angel.ml.fashion_clip import select_device

DEFAULT_MODELS = "fashion-clip,clip-laion2b,marqo-fashion-siglip,resnet50-imagenet"
BOOTSTRAP_METRICS = ("mAP", "P", "hit_rate")


def tables(report: dict[str, Any], k: int) -> list[Table]:
    models = report["models"]
    tests = report["tests"]
    reference = report["config"]["reference"]

    def star(model: str, key: str) -> str:
        row = tests.get(model, {}).get(key)
        significant = row and row["n"] and (row["ci_low"] > 0 or row["ci_high"] < 0)
        return "*" if significant else ""

    overall = []
    for model, info in models.items():
        result = info["retrieval"][str(k)]
        zero = info.get("zero_shot")
        overall.append(
            [
                model,
                f"{result['mAP']:.3f}{star(model, 'mAP')}",
                f"{result['P']:.3f}{star(model, 'P')}",
                f"{result['hit_rate']:.3f}{star(model, 'hit_rate')}",
                f"{result['nDCG']:.3f}",
                f"{info['macro_mAP']:.3f}",
                f"{zero['top1']:.3f}{star(model, 'zero_shot_top1')}" if zero else NA,
                f"{zero['top3']:.3f}" if zero else NA,
            ]
        )
    categories = report["config"]["crops_per_category"]
    per_category = [
        [f"{name} ({count})"]
        + [f"{models[model]['by_category'][name]['mAP']:.3f}" for model in models]
        for name, count in categories.items()
    ]
    mapping = [
        [name, str(count), ", ".join(CATEGORY_GROUPS[name])] for name, count in categories.items()
    ]
    crops = report["config"]["crops"]
    return [
        Table(
            "Real photos (Fashionpedia val): search with a cropped garment",
            [
                "Model",
                f"mAP@{k}",
                f"P@{k}",
                f"hit@{k}",
                f"nDCG@{k}",
                f"macro mAP@{k}",
                "zero-shot top-1",
                "zero-shot top-3",
            ],
            overall,
            f"{crops} garments from {report['config']['photos']} photos. `*` = the 95% "
            f"paired-bootstrap interval of the difference to `{reference}` excludes 0. Macro = "
            "mean over categories.",
        ),
        Table(f"Real photos: mAP@{k} by category (crops)", ["Category", *models], per_category),
        Table(
            "Fashionpedia category to catalogue article types",
            ["Category", "Crops", "Article types"],
            mapping,
        ),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--models", default=DEFAULT_MODELS, help=f"from {sorted(ENCODERS)}")
    parser.add_argument("--reference", default="fashion-clip", help="significance baseline")
    parser.add_argument("--dataset", type=Path, default=None, help="Kaggle catalogue")
    parser.add_argument("--fashionpedia", type=Path, default=Path("../../data/fashionpedia"))
    parser.add_argument("--per-category", type=int, default=150, help="most crops per category")
    parser.add_argument("--min-crops", type=int, default=10, help="skip smaller categories")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--bootstrap", type=int, default=2000, help="resamples")
    parser.add_argument("--cache", type=Path, default=Path("../../docs/perf/embeddings"))
    parser.add_argument("--out", type=Path, default=None, help="JSON; .md and .tex written beside")
    args = parser.parse_args()

    names = [name.strip() for name in args.models.split(",") if name.strip()]
    if args.reference not in names:
        parser.error(f"--reference {args.reference!r} must be one of --models")
    settings = get_settings()
    device = select_device(args.device)
    dataset = (args.dataset or settings.dataset_dir or Path()).expanduser()
    products, _ = load_catalog(dataset / "styles.csv", dataset / "images")
    paths = [p.image_path for p in products]
    labels = zero_shot_labels([p.article_type for p in products])
    product_types = np.asarray([labels.index(p.article_type) for p in products], dtype=np.int64)

    crops = select_crops(
        args.fashionpedia / "instances_attributes_val2020.json",
        min_area=settings.yolo_min_area,
        per_category=args.per_category,
        min_crops=args.min_crops,
        seed=args.seed,
    )
    categories = sorted({crop.category for crop in crops})
    crop_categories = np.asarray([categories.index(c.category) for c in crops], dtype=np.int64)
    matrix = group_matrix(categories, labels)
    arrays = np.stack(
        [
            crop_array(args.fashionpedia / "test", crop, padding=settings.yolo_padding, mode="pad")
            for crop in crops
        ]
    )
    photos = len({crop.file for crop in crops})
    print(f"{len(crops)} crops from {photos} photos, {len(categories)} categories, device={device}")

    models: dict[str, Any] = {}
    scores: dict[str, dict[str, np.ndarray]] = {}
    for name in names:
        encoder = build_encoder(name, device)
        encoder.load()
        embeddings = embed_catalogue(encoder, paths, mode="pad", root=args.cache)
        vectors = np.concatenate(
            [
                encoder.encode(arrays[i : i + args.batch_size])
                for i in range(0, len(arrays), args.batch_size)
            ]
        )
        ranked = exact_search(embeddings, vectors, max(args.k, 20))
        relevance, total = group_relevance(crop_categories, matrix, product_types, ranked)
        per_query = {m: metric_scores(relevance, total, args.k, m) for m in BOOTSTRAP_METRICS}
        by_category = {
            category: {
                "mAP": float(np.nanmean(per_query["mAP"][crop_categories == i])),
                "P": float(np.nanmean(per_query["P"][crop_categories == i])),
                "crops": int((crop_categories == i).sum()),
            }
            for i, category in enumerate(categories)
        }
        entry: dict[str, Any] = {
            "version": encoder.version,
            "retrieval": score_relevance(relevance, total, sorted({5, args.k, 20})),
            "macro_mAP": float(np.mean([row["mAP"] for row in by_category.values()])),
            "by_category": by_category,
        }
        texts = text_encoder(encoder)
        if texts:
            label_vectors = texts.encode_texts(zero_shot_prompts(labels))
            predicted = zero_shot_predictions(vectors, label_vectors, 3)
            allowed = matrix[crop_categories]
            entry["zero_shot"], top1 = zero_shot_accuracy(predicted, allowed, crop_categories)
            per_query["zero_shot_top1"] = top1
        scores[name] = per_query
        models[name] = entry
        encoder.close()
        if device.type == "mps":
            torch.mps.empty_cache()
        print(f"{name}: mAP@{args.k} {entry['retrieval'][str(args.k)]['mAP']:.3f}")

    tests = {
        name: {
            key: paired_bootstrap(
                scores[args.reference][key], values, resamples=args.bootstrap, seed=args.seed
            )
            for key, values in scores[name].items()
            if key in scores[args.reference]
        }
        for name in names
        if name != args.reference
    }
    licences = Counter(crop.license for crop in crops)
    report: dict[str, Any] = {
        "config": {
            "source": "Fashionpedia val 2020 (Flickr photos, CC BY 2.0 / CC BY-SA 2.0)",
            "photos": photos,
            "crops": len(crops),
            "crops_per_category": {
                c: int((crop_categories == i).sum()) for i, c in enumerate(categories)
            },
            "licence_ids": {str(k): v for k, v in sorted(licences.items())},
            "min_area": settings.yolo_min_area,
            "padding": settings.yolo_padding,
            "per_category": args.per_category,
            "min_crops": args.min_crops,
            "k": args.k,
            "device": device.type,
            "seed": args.seed,
            "reference": args.reference,
            "relevance": "result article type is in the crop category's group (CATEGORY_GROUPS)",
            "zero_shot_labels": len(labels),
        },
        "models": models,
        "tests": tests,
    }
    rendered = tables(report, args.k)
    markdown = "\n".join(f"### {t.title}\n\n" + markdown_table(t) for t in rendered)
    print("\n" + markdown)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
        args.out.with_suffix(".md").write_text(markdown)
        args.out.with_suffix(".tex").write_text("\n".join(latex_table(t) for t in rendered))
        print(f"written {args.out} (+ .md, .tex)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
