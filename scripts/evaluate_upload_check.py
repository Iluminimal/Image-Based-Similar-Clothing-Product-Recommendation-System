"""Агуулахын ажилтны зургийн шалгалтын босгыг хэмжинэ: "энэ зураг каталогийн бараатай төстэй юу?"

    cd apps/api && uv run python ../../scripts/evaluate_upload_check.py \\
        --out ../../docs/perf/upload-check.json

Оноо нь зургийн embedding болон каталогийн хамгийн ойр 5 барааны cosine төстэй байдлын дундаж
(`services/admin/photo_check.py`-тай ижил). Хэмжих зүйл:

  барааны зураг    каталогийн санамсаргүй бараа (өөрийг нь хасаж тооцно). Эдгээрийг анхааруулбал
                   хуурамч дохио
  бараа биш зураг  dataset-ийн каталогт ордоггүй ангиллууд (Personal Care: үнэртэй ус, будаг;
                   Sporting Goods) болон кодоор зурсан зураг. Эдгээрийг анхааруулах ёстой

Мөн каталог жижиг үед ижил босго яаж ажиллахыг санамсаргүй дэд каталогуудаар шалгана.

Хязгаарлалт: бүх зураг нэг dataset-ийн студийн зураг (эсвэл зохиомол). Агуулахын ажилтны утсаар
авсан жинхэнэ зураг ороогүй.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from PIL import Image, ImageDraw

from angel.core.config import get_settings
from angel.ingestion.cleaning import load_catalog
from angel.ml.benchmark.encoders import FashionClipEncoder
from angel.ml.benchmark.runner import embed_catalogue
from angel.ml.fashion_clip import select_device
from angel.ml.preprocess import load_image
from angel.services.admin.photo_check import NEIGHBOURS

OUTSIDE_CATALOGUE = ("Personal Care", "Sporting Goods")


def scores(
    catalogue: NDArray[np.float32], vectors: NDArray[np.float32], own: NDArray[np.int64] | None
) -> NDArray[np.float64]:
    """Query бүрийн оноо: хамгийн ойр `NEIGHBOURS` барааны төстэй байдлын дундаж."""
    result = np.empty(len(vectors))
    for start in range(0, len(vectors), 256):
        similarity = vectors[start : start + 256] @ catalogue.T
        if own is not None:
            rows = own[start : start + 256]
            inside = rows >= 0
            similarity[np.flatnonzero(inside), rows[inside]] = -np.inf
        top = np.partition(similarity, -NEIGHBOURS, axis=1)[:, -NEIGHBOURS:]
        result[start : start + 256] = top.mean(axis=1)
    return result


def drawn_pictures(count: int, seed: int) -> list[Image.Image]:
    """Бараа биш нь тодорхой зохиомол зураг: нэг өнгө, шилжилт, шуугиан, санамсаргүй дүрс."""
    rng = np.random.default_rng(seed)
    pictures: list[Image.Image] = []
    for index in range(count):
        kind = index % 4
        colour = tuple(int(v) for v in rng.integers(0, 256, 3))
        if kind == 0:
            pictures.append(Image.new("RGB", (600, 800), colour))
        elif kind == 1:
            ramp = np.linspace(0, 1, 800)[:, None, None]
            other = rng.integers(0, 256, 3)
            column = np.array(colour) * (1 - ramp) + other * ramp
            pictures.append(Image.fromarray(np.repeat(column, 600, axis=1).astype(np.uint8)))
        elif kind == 2:
            noise = rng.integers(0, 256, (800, 600, 3), dtype=np.uint8)
            pictures.append(Image.fromarray(noise))
        else:
            picture = Image.new("RGB", (600, 800), (255, 255, 255))
            draw = ImageDraw.Draw(picture)
            for _ in range(12):
                x, y = (int(v) for v in rng.integers(0, 500, 2))
                size = int(rng.integers(40, 260))
                fill = tuple(int(v) for v in rng.integers(0, 256, 3))
                shape = draw.rectangle if rng.random() < 0.5 else draw.ellipse
                shape((x, y, x + size, y + size), fill=fill)
            pictures.append(picture)
    return pictures


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--products", type=int, default=1000, help="барааны зургийн тоо")
    parser.add_argument("--outside", type=int, default=500, help="каталогийн гадуурх зургийн тоо")
    parser.add_argument("--drawn", type=int, default=100, help="зохиомол зургийн тоо")
    parser.add_argument("--false-alarms", type=float, default=0.01, help="зөвшөөрөх хуурамч дохио")
    parser.add_argument("--sizes", default="500,1000,2000,5000,10000", help="дэд каталогийн хэмжээ")
    parser.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument("--cache", type=Path, default=Path("../../docs/perf/embeddings"))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    dataset = (args.dataset or get_settings().dataset_dir or Path()).expanduser()
    products, _ = load_catalog(dataset / "styles.csv", dataset / "images")
    rng = np.random.default_rng(args.seed)

    encoder = FashionClipEncoder(select_device(args.device))
    encoder.load()
    embedder = encoder._embedder
    catalogue = embed_catalogue(
        encoder, [p.image_path for p in products], mode="pad", root=args.cache
    )

    def embed(pictures: list[Image.Image]) -> NDArray[np.float32]:
        parts = [embedder.embed_images(pictures[i : i + 32]) for i in range(0, len(pictures), 32)]
        return np.concatenate(parts)

    own = np.sort(rng.choice(len(products), min(args.products, len(products)), replace=False))

    styles = pd.read_csv(dataset / "styles.csv", on_bad_lines="skip")
    outside: dict[str, NDArray[np.float32]] = {}
    for category in OUTSIDE_CATALOGUE:
        ids = styles.loc[styles["masterCategory"] == category, "id"].to_numpy()
        paths = [p for i in ids if (p := dataset / "images" / f"{i}.jpg").is_file()]
        take = min(args.outside, len(paths))
        chosen = rng.choice(len(paths), take, replace=False)
        outside[category] = embed([load_image(paths[i], min_side=800) for i in chosen])
    outside["drawn pictures"] = embed(drawn_pictures(args.drawn, args.seed))

    own_scores = scores(catalogue, catalogue[own], own)
    outside_scores = {name: scores(catalogue, v, None) for name, v in outside.items()}
    threshold = float(np.quantile(own_scores, args.false_alarms))

    def flagged(values: NDArray[np.float64], limit: float) -> float:
        return float((values < limit).mean())

    by_type: dict[str, list[bool]] = {}
    for row, value in zip(own, own_scores, strict=True):
        by_type.setdefault(products[row].article_type or "?", []).append(value < threshold)

    sizes: dict[str, dict[str, float]] = {}
    for size in [int(s) for s in args.sizes.split(",") if int(s) < len(products)] + [len(products)]:
        subset = np.sort(rng.choice(len(products), size, replace=False))
        position = np.full(len(products), -1)
        position[subset] = np.arange(size)
        row = {
            "products_flagged": flagged(
                scores(catalogue[subset], catalogue[own], position[own]), threshold
            )
        }
        for name, vectors in outside.items():
            row[f"{name} flagged"] = flagged(scores(catalogue[subset], vectors, None), threshold)
        sizes[str(size)] = row

    report: dict[str, Any] = {
        "config": {
            "catalogue_size": len(products),
            "neighbours": NEIGHBOURS,
            "seed": args.seed,
            "target_false_alarms": args.false_alarms,
            "note": "dataset studio photos and drawn pictures; no warehouse phone photos",
        },
        "threshold": threshold,
        "sets": {
            "catalogue products": {
                "images": len(own),
                "flagged": flagged(own_scores, threshold),
                "median_score": float(np.median(own_scores)),
            },
            **{
                name: {
                    "images": len(values),
                    "flagged": flagged(values, threshold),
                    "median_score": float(np.median(values)),
                }
                for name, values in outside_scores.items()
            },
        },
        "most_flagged_article_types": {
            name: {"images": len(hits), "flagged": int(sum(hits))}
            for name, hits in sorted(by_type.items(), key=lambda kv: -sum(kv[1]))[:6]
            if sum(hits)
        },
        "by_catalogue_size": sizes,
    }
    print(json.dumps(report, indent=2))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"written {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
