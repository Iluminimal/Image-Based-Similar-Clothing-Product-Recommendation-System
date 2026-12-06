"""Ганц бүтээгдэхүүнтэй зураг дээр YOLO хайлтад яаж нөлөөлөхийг хэмжинэ.

    cd apps/api && uv run python ../../scripts/evaluate_single_item.py \\
        --out ../../docs/perf/single-item.json

Каталогоос санамсаргүй (тогтмол seed) сонгосон зураг бүрийг хэрэглэгчийн оруулсан зураг шиг хоёр
аргаар хайна:

  whole  бүтэн зургийг embed хийнэ (YOLO-гүй)
  yolo   localizer-ийн эхний хэсгийг embed хийнэ (дэлгүүрийн хайлт эхэлж үзүүлдэг хэсэг).
         Юу ч олдоогүй бол энэ нь бүтэн зураг.

Бүтээгдэхүүн өөрийгөө үр дүнд оруулахгүй. Мөн эхний хэсгийн label тухайн барааны төрөлд тохирсон
эсэхийг тоолно.

`framing` хэсэг нь буруу label загварын алдаа уу, зургийн багтаамжийнх уу гэдгийг шалгана: төрөл
бүрийн эхний зургуудыг байгаагаар нь, мөн 2, 3 дахин том цагаан дэвсгэрийн голд тавьж таниулна.

Хязгаарлалт: эдгээр нь каталогийн ойроос авсан студийн зураг, хэрэглэгчийн гэрэл зураг биш.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from angel.core.config import get_settings
from angel.ingestion.cleaning import load_catalog
from angel.ml.benchmark.encoders import FashionClipEncoder
from angel.ml.benchmark.retrieval import LEVELS, build_codes, paired_bootstrap, per_query_ap, score
from angel.ml.benchmark.runner import embed_catalogue
from angel.ml.fashion_clip import select_device
from angel.ml.preprocess import load_image
from angel.ml.yolo import YoloGarmentLocalizer

# Эдгээр төрлийн барааг detector ямар label-аар таних ёстой вэ.
EXPECTED_LABELS: dict[str, frozenset[str]] = {
    "Casual Shoes": frozenset({"shoe"}),
    "Sports Shoes": frozenset({"shoe"}),
    "Formal Shoes": frozenset({"shoe"}),
    "Heels": frozenset({"shoe"}),
    "Flats": frozenset({"shoe"}),
    "Watches": frozenset({"watch"}),
    "Handbags": frozenset({"bag, wallet"}),
    "Backpacks": frozenset({"bag, wallet"}),
    "Tshirts": frozenset({"top, t-shirt, sweatshirt", "shirt, blouse"}),
    "Shirts": frozenset({"shirt, blouse", "top, t-shirt, sweatshirt"}),
    "Jeans": frozenset({"pants"}),
}
FRAMING_TYPES = ("Casual Shoes", "Watches", "Handbags", "Tshirts")
FRAMING_SCALES = (1, 2, 3)  # дэвсгэр нь зургаас хэд дахин том бэ (1 = каталогт байгаагаар)


def framed(photo: Image.Image, scale: int) -> Image.Image:
    """Зургийг `scale` дахин том цагаан дэвсгэрийн голд тавина: бараа кадрт жижиг харагдана."""
    if scale == 1:
        return photo
    canvas = Image.new("RGB", (photo.width * scale, photo.height * scale), (255, 255, 255))
    canvas.paste(photo, ((canvas.width - photo.width) // 2, (canvas.height - photo.height) // 2))
    return canvas


def nearest(
    catalogue: NDArray[np.float32], vectors: NDArray[np.float32], own: NDArray[np.int64], k: int
) -> NDArray[np.int64]:
    """Query vector бүрт хамгийн ойр k бүтээгдэхүүний мөр, тухайн барааг өөрийг нь оруулахгүй."""
    similarity = vectors @ catalogue.T
    similarity[np.arange(len(own)), own] = -np.inf
    top = np.argpartition(-similarity, k, axis=1)[:, :k]
    order = np.argsort(-np.take_along_axis(similarity, top, axis=1), axis=1)
    return np.take_along_axis(top, order, axis=1).astype(np.int64)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--images", type=int, default=1200)
    parser.add_argument("--ks", default="5,10,20")
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--framing-images", type=int, default=40, help="төрөл бүрийн зургийн тоо")
    parser.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument("--cache", type=Path, default=Path("../../docs/perf/embeddings"))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    ks = sorted({int(k) for k in args.ks.split(",")})
    device = select_device(args.device)

    dataset = (args.dataset or get_settings().dataset_dir or Path()).expanduser()
    products, _ = load_catalog(dataset / "styles.csv", dataset / "images")
    codes = build_codes(
        [p.article_type for p in products],
        [p.base_colour for p in products],
        [p.gender for p in products],
    )
    rng = np.random.default_rng(args.seed)
    queries = np.sort(rng.choice(len(products), min(args.images, len(products)), replace=False))

    encoder = FashionClipEncoder(device)
    encoder.load()
    embedder = encoder._embedder
    catalogue = embed_catalogue(
        encoder, [p.image_path for p in products], mode="pad", root=args.cache
    )
    yolo = YoloGarmentLocalizer(device=device)
    yolo.load()

    vectors: dict[str, list[NDArray[np.float32]]] = {"whole": [], "yolo": []}
    top_labels: list[str | None] = []
    for start in range(0, len(queries), args.batch):
        rows = queries[start : start + args.batch]
        photos = [load_image(products[row].image_path, min_side=800) for row in rows]
        first = [yolo.locate(photo)[0] for photo in photos]
        top_labels.extend(region.label for region in first)
        vectors["whole"].append(embedder.embed_images(photos))
        vectors["yolo"].append(embedder.embed_images([region.image for region in first]))
        print(f"  {start + len(rows)}/{len(queries)} images", flush=True)

    k = max(ks)
    ranked = {
        name: nearest(catalogue, np.concatenate(parts), queries, k)
        for name, parts in vectors.items()
    }
    retrieval = {name: score(codes, queries, found, ks) for name, found in ranked.items()}
    difference = {
        level: paired_bootstrap(
            per_query_ap(codes, queries, ranked["whole"], level, 10),
            per_query_ap(codes, queries, ranked["yolo"], level, 10),
        )
        for level in LEVELS
    }

    by_group: dict[str, dict[str, float | int]] = {}
    groups = np.array([products[row].master_category for row in queries])
    per_query = {
        name: per_query_ap(codes, queries, found, "category", 10) for name, found in ranked.items()
    }
    for group in sorted(set(groups.tolist())):
        mine = groups == group
        by_group[group] = {
            "images": int(mine.sum()),
            "whole": float(np.nanmean(per_query["whole"][mine])),
            "yolo": float(np.nanmean(per_query["yolo"][mine])),
        }

    labels: dict[str, dict[str, Any]] = {}
    for article_type, expected in EXPECTED_LABELS.items():
        found_labels = [
            label
            for row, label in zip(queries, top_labels, strict=True)
            if products[row].article_type == article_type
        ]
        if found_labels:
            labels[article_type] = {
                "images": len(found_labels),
                "right_label": sum(label in expected for label in found_labels) / len(found_labels),
                "most_common": dict(
                    Counter(label or "(none)" for label in found_labels).most_common(4)
                ),
            }

    framing: dict[str, dict[str, Any]] = {}
    for article_type in FRAMING_TYPES:
        picked = [p for p in products if p.article_type == article_type][: args.framing_images]
        by_scale: dict[str, Any] = {"images": len(picked)}
        for scale in FRAMING_SCALES:
            seen = [
                yolo.locate(framed(load_image(p.image_path, min_side=800), scale))[0].label
                for p in picked
            ]
            by_scale[f"canvas_x{scale}"] = {
                "right_label": sum(label in EXPECTED_LABELS[article_type] for label in seen)
                / max(len(seen), 1),
                "most_common": dict(Counter(label or "(none)" for label in seen).most_common(3)),
            }
        framing[article_type] = by_scale

    report: dict[str, Any] = {
        "config": {
            "images": len(queries),
            "catalogue_size": len(products),
            "seed": args.seed,
            "device": str(device),
            "yolo": {"confidence": 0.25, "max_regions": 5, "padding": 0.05},
            "note": "single-item studio photos from the catalogue, see the script docstring",
        },
        "detected_share": sum(label is not None for label in top_labels) / len(top_labels),
        "retrieval": retrieval,
        "yolo_minus_whole_ap10": difference,
        "category_map10_by_master_category": by_group,
        "top_label_by_article_type": labels,
        "framing": framing,
    }
    for name in ("whole", "yolo"):
        row10 = {level: round(retrieval[name][level]["10"]["mAP"], 3) for level in LEVELS}
        print(f"{name:6s} mAP@10 {row10}")
    print(f"detected something in {report['detected_share']:.1%} of images")
    print(json.dumps({"difference": difference, "by_group": by_group}, indent=1))
    print(json.dumps(labels, indent=1))
    for article_type, row in framing.items():
        shares = ", ".join(f"x{s} {row[f'canvas_x{s}']['right_label']:.0%}" for s in FRAMING_SCALES)
        print(f"framing {article_type:13s} right label: {shares}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"written {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
