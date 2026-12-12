"""Embedding загваруудыг (FashionCLIP, энгийн CLIP, Marqo-FashionSigLIP, ResNet-50) апп-д хийдэг бүх
ажлаар нь харьцуулна.

    cd apps/api && uv run --group bench python ../../scripts/benchmark_models.py --limit 2000
    cd apps/api && uv run --group bench python ../../scripts/benchmark_models.py \\
        --out ../../docs/perf/models.json          # бүх каталог, анх удаа удаан (кэшлэдэг)

Ажлууд (`--tasks`):
- image: зургаар хайх. Query = каталогийн нэг бараа, хайлт exact (HNSW-гүй, cosine), query бараа
  өөрөө үр дүнд орохгүй. Label таарвал relevant (article type / + өнгө / + хүйс).
- text: текстээр хайх. Каталогт байгаа label хослол бүрээс апп-ынх шиг англи query
  ("blue shirts men").
- refine: үгээр тодруулах. Барааны зураг + өөр өнгөний үг, апп-ын `combine_vectors`, хэд хэдэн жин.
- zeroshot: зургаас ангилал таних, апп-ын "a photo of {label}" prompt.
- cost: MPS, CPU дээрх encode хугацаа, ачаалах хугацаа, параметрийн тоо, хэмжээ.
Текст хэсэггүй загвар (ResNet-50) text, refine, zeroshot-д оролцохгүй. Reference загвартай
харьцуулсан paired-bootstrap итгэлийн завсар. Ажиллаж буй сервист (DB, pgvector) хүрэхгүй.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import torch

from angel.core.config import get_settings
from angel.ingestion.cleaning import load_catalog
from angel.ml import metrics
from angel.ml.benchmark.encoders import (
    ENCODERS,
    ImageEncoder,
    TextEncoder,
    build_encoder,
    text_encoder,
)
from angel.ml.benchmark.report import render_latex, render_markdown
from angel.ml.benchmark.retrieval import (
    LEVELS,
    RELEVANCE,
    build_codes,
    exact_neighbours,
    exact_search,
    metric_scores,
    paired_bootstrap,
    per_query,
    random_neighbours,
    score,
    score_relevance,
)
from angel.ml.benchmark.runner import (
    embed_catalogue,
    load_array,
    measure_latency,
    measure_text_latency,
)
from angel.ml.benchmark.text_tasks import (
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
from angel.ml.classifier import PROMPT_TEMPLATE
from angel.ml.fashion_clip import select_device

DEFAULT_MODELS = "fashion-clip,clip-laion2b,marqo-fashion-siglip,resnet50-imagenet"
TASKS = ("image", "text", "refine", "zeroshot", "cost")
REFINE_WEIGHTS = (0.0, 0.3, 0.5, 0.65, 0.8, 0.9)
# pgvector 0.8: HNSW индекс `vector` төрөлд ийм хэмжээс хүртэл (0.8.7 дээр шалгасан).
PGVECTOR_HNSW_MAX_DIM = 2000
LATENCY_TEXT = "blue shirts men"  # нэг ердийн хайлт

Scores = dict[
    str, dict[str, dict[str, metrics.Scores]]
]  # task -> model -> key -> query бүрийн оноо


def encode_texts(encoder: TextEncoder, texts: list[str], batch: int = 256) -> np.ndarray:
    return np.concatenate(
        [encoder.encode_texts(texts[i : i + batch]) for i in range(0, len(texts), batch)]
    )


def measure_cost(
    name: str,
    encoder: ImageEncoder,
    texts: TextEncoder | None,
    probe: np.ndarray,
    device: torch.device,
    load_s: float,
    cpu_repeats: int,
) -> dict[str, Any]:
    """Ачаалах хугацаа, параметр, текстийн хугацаа, CPU дээрх хугацаа (deployment-ийн Docker)."""
    cost: dict[str, Any] = {
        "load_s": round(load_s, 2),
        "text_params_m": round(texts.text_parameters() / 1e6, 2) if texts else None,
        "hnsw_vector_index": encoder.dimension <= PGVECTOR_HNSW_MAX_DIM,
    }
    text_latency: dict[str, dict[str, float]] = {}
    if texts:
        text_latency[device.type] = measure_text_latency(texts, LATENCY_TEXT)
    if device.type != "cpu":
        cpu = build_encoder(name, torch.device("cpu"))
        started = time.perf_counter()
        cpu.load()
        cost["load_s_cpu"] = round(time.perf_counter() - started, 2)
        cost["cpu_latency"] = measure_latency(cpu, probe, batch_sizes=(1,), repeats=cpu_repeats)
        cpu_texts = text_encoder(cpu)
        if cpu_texts:
            text_latency["cpu"] = measure_text_latency(cpu_texts, LATENCY_TEXT, repeats=cpu_repeats)
        cpu.close()
    cost["text_latency"] = text_latency
    return cost


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--models", default=DEFAULT_MODELS, help=f"from {sorted(ENCODERS)}")
    parser.add_argument("--reference", default="fashion-clip", help="significance baseline")
    parser.add_argument("--tasks", default=",".join(TASKS), help=f"from {TASKS}")
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument(
        "--limit", type=int, default=0, help="random subset of the catalogue; 0 = everything"
    )
    parser.add_argument("--n", type=int, default=0, help="image queries; 0 = every product")
    parser.add_argument("--ks", default="5,10,20")
    parser.add_argument("--k-report", type=int, default=10, help="K for the tables and bootstrap")
    parser.add_argument("--resize-mode", default="pad", choices=["pad", "crop"])
    parser.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--bootstrap", type=int, default=2000, help="resamples")
    parser.add_argument(
        "--text-min-products", type=int, default=10, help="products a text query must match"
    )
    parser.add_argument("--refine-n", type=int, default=3000, help="refine queries")
    parser.add_argument("--refine-palette", type=int, default=12, help="most common colours used")
    parser.add_argument(
        "--refine-min-target", type=int, default=5, help="products of that type in the new colour"
    )
    parser.add_argument("--cpu-repeats", type=int, default=20)
    parser.add_argument("--cache", type=Path, default=Path("../../docs/perf/embeddings"))
    parser.add_argument("--out", type=Path, default=None, help="JSON; .md and .tex written beside")
    args = parser.parse_args()

    names = [name.strip() for name in args.models.split(",") if name.strip()]
    tasks = {task.strip() for task in args.tasks.split(",") if task.strip()}
    if args.reference not in names:
        parser.error(f"--reference {args.reference!r} must be one of --models")
    if unknown := tasks - set(TASKS):
        parser.error(f"unknown tasks {sorted(unknown)}; choose from {TASKS}")
    ks = sorted({int(k) for k in args.ks.split(",")} | {args.k_report})
    k = args.k_report
    device = select_device(args.device)
    settings = get_settings()

    dataset = (args.dataset or settings.dataset_dir or Path()).expanduser()
    products, _ = load_catalog(dataset / "styles.csv", dataset / "images")
    rng = np.random.default_rng(args.seed)
    if args.limit and args.limit < len(products):
        keep = np.sort(rng.choice(len(products), args.limit, replace=False))
        products = [products[i] for i in keep]
    paths = [p.image_path for p in products]
    types = [p.article_type for p in products]
    colours = [p.base_colour for p in products]
    genders = [p.gender for p in products]
    masters = np.asarray([p.master_category for p in products])
    codes = build_codes(types, colours, genders)
    size = len(products)
    queries = (
        np.arange(size, dtype=np.int64)
        if not args.n or args.n >= size
        else np.sort(rng.choice(size, args.n, replace=False)).astype(np.int64)
    )
    print(f"{size} products, {len(queries)} queries, device={device}, tasks={sorted(tasks)}")

    texts_by_row = {
        "category": [query_text(t) for t in types],
        "colour": [query_text(t, c) for t, c in zip(types, colours, strict=True)],
        "strict": [query_text(t, c, g) for t, c, g in zip(types, colours, genders, strict=True)],
    }
    text_queries = {
        level: label_queries(codes[level], texts_by_row[level], args.text_min_products)
        for level in LEVELS
    }
    palette = colour_palette(colours, args.refine_palette)
    refine = refine_queries(
        types, colours, palette, n=args.refine_n, min_target=args.refine_min_target, seed=args.seed
    )
    app_weight = settings.hybrid_text_weight
    weights = sorted(set(REFINE_WEIGHTS) | {app_weight})
    labels = zero_shot_labels(types)
    truth = np.asarray([labels.index(t) for t in types], dtype=np.int64)
    allowed = np.zeros((size, len(labels)), dtype=np.bool_)
    allowed[np.arange(size), truth] = True

    probe = np.stack([load_array(path, args.resize_mode) for path in paths[:32]])
    models: dict[str, Any] = {}
    scores: Scores = defaultdict(lambda: defaultdict(dict))
    for name in names:
        encoder = build_encoder(name, device)
        started = time.perf_counter()
        encoder.load()
        load_s = time.perf_counter() - started
        embeddings = embed_catalogue(
            encoder,
            paths,
            mode=args.resize_mode,
            root=args.cache,
            batch_size=args.batch_size,
            workers=args.workers,
        )
        texts = text_encoder(encoder)
        entry: dict[str, Any] = {
            "version": encoder.version,
            "dimension": encoder.dimension,
            "vision_params_m": round(encoder.parameters() / 1e6, 2),
            "catalogue_embeddings_mb": round(embeddings.nbytes / 1e6, 1),
        }
        if "image" in tasks:
            ranked = exact_neighbours(embeddings, queries, max(ks))
            entry["metrics"] = score(codes, queries, ranked, ks)
            for level in LEVELS:
                for metric in ("mAP", "P", "nDCG", "hit_rate"):
                    scores["image"][name][f"{level}/{metric}"] = per_query(
                        codes, queries, ranked, level, k, metric
                    )
            ap = scores["image"][name]["category/mAP"]
            entry["by_master_category"] = {
                master: {
                    "mAP": float(np.nanmean(ap[masters[queries] == master])),
                    "queries": int((masters[queries] == master).sum()),
                }
                for master in sorted(set(masters.tolist()))
            }
        if texts and "text" in tasks:
            entry["text"] = {}
            for level in LEVELS:
                found = exact_search(
                    embeddings, encode_texts(texts, text_queries[level].texts), max(ks)
                )
                relevance, total = code_relevance(codes[level], text_queries[level].codes, found)
                entry["text"][level] = score_relevance(relevance, total, ks)
                scores["text"][name][f"{level}/mAP"] = metric_scores(relevance, total, k, "mAP")
        if texts and "refine" in tasks:
            colour_vectors = encode_texts(texts, [colour.lower() for colour in palette])
            entry["refine"] = {}
            for weight in weights:
                found = refine_search(embeddings, colour_vectors, refine, weight, k)
                criteria = refine_relevance(types, colours, refine, found)
                entry["refine"][f"{weight:g}"] = {
                    criterion: {
                        metric: metrics.mean_valid(metric_scores(relevance, total, k, metric))[0]
                        for metric in ("P", "hit_rate", "mAP")
                    }
                    for criterion, (relevance, total) in criteria.items()
                }
                if weight == app_weight:
                    scores["refine"][name]["both/P"] = metric_scores(*criteria["both"], k, "P")
        if texts and "zeroshot" in tasks:
            label_vectors = encode_texts(texts, zero_shot_prompts(labels))
            predicted = zero_shot_predictions(embeddings, label_vectors, 3)
            entry["zero_shot"], top1 = zero_shot_accuracy(predicted, allowed, truth)
            scores["zero_shot"][name]["top1"] = top1
        if "cost" in tasks:
            entry["latency"] = measure_latency(encoder, probe)
            entry["cost"] = measure_cost(
                name, encoder, texts, probe, device, load_s, args.cpu_repeats
            )
        models[name] = entry
        encoder.close()
        if device.type == "mps":
            torch.mps.empty_cache()
        print(f"{name}: done")

    tests = {
        task: {
            name: {
                key: paired_bootstrap(
                    per_model[args.reference][key],
                    values,
                    resamples=args.bootstrap,
                    seed=args.seed,
                )
                for key, values in per_model[name].items()
            }
            for name in per_model
            if name != args.reference
        }
        for task, per_model in scores.items()
        if args.reference in per_model
    }
    report: dict[str, Any] = {
        "config": {
            "catalogue_size": size,
            "queries": len(queries),
            "ks": ks,
            "k_report": k,
            "tasks": sorted(tasks),
            "input": f"{args.resize_mode} (same 224x224 uint8 array for every model)",
            "device": device.type,
            "seed": args.seed,
            "reference": args.reference,
            "relevance": RELEVANCE,
            "search": "exact cosine (no ANN index), query product excluded",
            "text_queries": {level: len(text_queries[level].texts) for level in LEVELS},
            "text_min_products": args.text_min_products,
            "text_examples": {level: text_queries[level].texts[:3] for level in LEVELS},
            "refine": {
                "queries": len(refine.rows),
                "palette": palette,
                "min_target": args.refine_min_target,
                "weights": weights,
                "app_weight": app_weight,
            },
            "zero_shot": {"labels": len(labels), "prompt": PROMPT_TEMPLATE},
            "latency_text": LATENCY_TEXT,
        },
        "models": models,
    }
    if "image" in tasks:
        report["random_baseline"] = score(
            codes, queries, random_neighbours(size, queries, max(ks), args.seed), ks
        )
        report["significance"] = {
            name: {level: tests["image"][name][f"{level}/mAP"] for level in LEVELS}
            for name in tests["image"]
        }
    if "text" in tasks:
        report["text_random"] = {}
        for level in LEVELS:
            found = rng.integers(0, size, size=(len(text_queries[level].codes), max(ks)))
            report["text_random"][level] = score_relevance(
                *code_relevance(codes[level], text_queries[level].codes, found), ks
            )
    report["tests"] = tests
    markdown = render_markdown(report, k)
    print("\n" + markdown)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
        args.out.with_suffix(".md").write_text(markdown)
        args.out.with_suffix(".tex").write_text(render_latex(report, k))
        print(f"written {args.out} (+ .md, .tex)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
