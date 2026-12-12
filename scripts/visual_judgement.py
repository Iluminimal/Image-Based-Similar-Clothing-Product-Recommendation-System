"""Хоёр загварын хайлтын үр дүнг нүдээр, аль загвар болохыг нь мэдэхгүйгээр (сохор) харьцуулна.

    cd apps/api && uv run --group bench python ../../scripts/visual_judgement.py make
    # out-dir-ийн set*-*.jpg зургуудыг үзэж, сонголтыг JSON-д бичнэ: {"set1/c01": "A" | "B" | "tie"}
    cd apps/api && uv run python ../../scripts/visual_judgement.py score choices.json \\
        --out ../../docs/perf/visual-judgement.json

Query бүрт (каталогийн бараа эсвэл Fashionpedia-ийн бодит зургаас тайрсан хувцас) хоёр загварын
эхний 5 үр дүнг A, B мөр болгон харуулна. Аль мөр аль загварынх, аль set аль хосынх болохыг
санамсаргүй сольж, түлхүүрийг `key.json`-д хадгална. Түлхүүрийг үнэлгээ дуусах хүртэл нээхгүй.
Хоёр загвар яг ижил 5 үр дүн буцаавал зургийг үүсгэхгүй, тэнцсэн гэж тооцно. `score` нь хос бүрийн
ялалт, тэнцээ, sign test-ийн p утгыг гаргана.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image, ImageDraw

from angel.core.config import get_settings
from angel.ingestion.cleaning import load_catalog
from angel.ml.benchmark.encoders import build_encoder
from angel.ml.benchmark.fashionpedia import Crop, crop_array, select_crops
from angel.ml.benchmark.report import Table, markdown_table
from angel.ml.benchmark.retrieval import exact_search
from angel.ml.benchmark.runner import embed_catalogue
from angel.ml.fashion_clip import select_device
from angel.ml.localizer import Box
from angel.ml.yolo import pad_box

REFERENCE = "fashion-clip"
OTHERS = ("marqo-fashion-siglip", "clip-laion2b")
TOP = 5
THUMB = 150
QUERY = 220
PANELS_PER_IMAGE = 2


def _fit(image: Image.Image, side: int) -> Image.Image:
    image = image.convert("RGB")
    image.thumbnail((side, side))
    canvas = Image.new("RGB", (side, side), "white")
    canvas.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
    return canvas


def _open(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return image.convert("RGB")


def _crop_image(images_dir: Path, crop: Crop, padding: float) -> Image.Image:
    with Image.open(images_dir / crop.file) as image:
        rgb = image.convert("RGB")
    box: Box = pad_box(crop.box, padding)
    return rgb.crop(box.to_pixels(*rgb.size))


def _panel(label: str, query: Image.Image, rows: dict[str, list[Path]]) -> Image.Image:
    gap, left = 8, QUERY + 40
    height = 30 + len(rows) * (THUMB + gap)
    panel = Image.new("RGB", (left + TOP * (THUMB + gap), max(height, QUERY + 40)), "white")
    draw = ImageDraw.Draw(panel)
    draw.text((8, 6), label, fill="black")
    panel.paste(_fit(query, QUERY), (8, 26))
    for r, (name, paths) in enumerate(rows.items()):
        y = 26 + r * (THUMB + gap)
        draw.text((QUERY + 16, y + THUMB // 2), name, fill="black")
        for c, path in enumerate(paths):
            with Image.open(path) as thumb:
                panel.paste(_fit(thumb, THUMB), (left + c * (THUMB + gap), y))
    return panel


def make(args: argparse.Namespace) -> int:
    settings = get_settings()
    device = select_device(args.device)
    dataset = (args.dataset or settings.dataset_dir or Path()).expanduser()
    products, _ = load_catalog(dataset / "styles.csv", dataset / "images")
    paths = [p.image_path for p in products]
    rng = np.random.default_rng(args.seed)
    catalogue_rows = np.sort(rng.choice(len(products), args.catalogue, replace=False))
    crops = select_crops(
        args.fashionpedia / "instances_attributes_val2020.json",
        min_area=settings.yolo_min_area,
        per_category=150,
        min_crops=10,
        seed=args.seed,
    )
    real = [crops[i] for i in sorted(rng.choice(len(crops), args.real, replace=False))]
    images_dir = args.fashionpedia / "test"
    real_arrays = np.stack(
        [crop_array(images_dir, c, padding=settings.yolo_padding, mode="pad") for c in real]
    )
    queries: list[tuple[str, Image.Image]] = [
        (f"c{i + 1:02d}", _open(paths[row])) for i, row in enumerate(catalogue_rows)
    ] + [
        (f"r{i + 1:02d}", _crop_image(images_dir, c, settings.yolo_padding))
        for i, c in enumerate(real)
    ]

    results: dict[str, list[list[int]]] = {}
    for name in (REFERENCE, *OTHERS):
        encoder = build_encoder(name, device)
        encoder.load()
        embeddings = embed_catalogue(encoder, paths, mode="pad", root=args.cache)
        from_catalogue = exact_search(
            embeddings, embeddings[catalogue_rows], TOP, exclude=catalogue_rows.astype(np.int64)
        )
        from_photos = exact_search(embeddings, encoder.encode(real_arrays), TOP)
        results[name] = np.concatenate([from_catalogue, from_photos]).tolist()
        encoder.close()
        if device.type == "mps":
            torch.mps.empty_cache()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    sets = [f"set{i + 1}" for i in range(len(OTHERS))]
    order = rng.permutation(len(OTHERS))
    key: dict[str, Any] = {"sets": {}, "rows": {}, "identical": [], "queries": {}}
    for set_name, other_index in zip(sets, order, strict=True):
        other = OTHERS[other_index]
        key["sets"][set_name] = [REFERENCE, other]
        panels: list[Image.Image] = []
        for q, (query_id, query_image) in enumerate(queries):
            item = f"{set_name}/{query_id}"
            pair = {REFERENCE: results[REFERENCE][q], other: results[other][q]}
            if pair[REFERENCE] == pair[other]:
                key["identical"].append(item)
                continue
            first = REFERENCE if rng.random() < 0.5 else other
            second = other if first == REFERENCE else REFERENCE
            key["rows"][item] = {"A": first, "B": second}
            rows = {"A": [paths[i] for i in pair[first]], "B": [paths[i] for i in pair[second]]}
            panels.append(_panel(item, query_image, rows))
        for start in range(0, len(panels), PANELS_PER_IMAGE):
            group = panels[start : start + PANELS_PER_IMAGE]
            sheet = Image.new("RGB", (group[0].width, sum(p.height for p in group)), "white")
            y = 0
            for panel in group:
                sheet.paste(panel, (0, y))
                y += panel.height
            sheet.save(
                args.out_dir / f"{set_name}-{start // PANELS_PER_IMAGE + 1:02d}.jpg", quality=88
            )
    key["queries"] = {
        **{f"c{i + 1:02d}": {"catalogue_row": int(row)} for i, row in enumerate(catalogue_rows)},
        **{
            f"r{i + 1:02d}": {"photo": c.file, "category": c.category, "licence": c.license}
            for i, c in enumerate(real)
        },
    }
    (args.out_dir / "key.json").write_text(json.dumps(key, indent=2) + "\n")
    shown = len(key["rows"])
    print(f"{shown} panels written to {args.out_dir}; {len(key['identical'])} identical (ties)")
    return 0


def sign_test(wins: int, losses: int) -> float:
    """Хоёр талт sign test (тэнцээг хасна): тэнцүү магадлалтай үед ийм эсвэл илүү тэгш бус үр дүн
    гарах магадлал."""
    n = wins + losses
    if n == 0:
        return 1.0
    extreme = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(extreme + 1)) / float(2**n)
    return min(1.0, 2 * tail)


def score(args: argparse.Namespace) -> int:
    key = json.loads((args.out_dir / "key.json").read_text())
    choices: dict[str, str] = json.loads(args.choices.read_text())
    missing = sorted(set(key["rows"]) - set(choices))
    if missing:
        raise SystemExit(f"no choice for {missing}")
    summary: dict[str, Any] = {}
    for set_name, (reference, other) in key["sets"].items():
        for source, prefix in (("all", ""), ("catalogue", "c"), ("real photos", "r")):
            counts = {reference: 0, other: 0, "tie": 0, "identical": 0}
            for item in key["identical"]:
                if item.startswith(f"{set_name}/{prefix}"):
                    counts["identical"] += 1
            for item, rows in key["rows"].items():
                if not item.startswith(f"{set_name}/{prefix}"):
                    continue
                choice = choices[item]
                counts[rows.get(choice, "tie")] += 1
            counts_out = dict(counts)
            counts_out["p_sign_test"] = sign_test(counts[reference], counts[other])
            summary.setdefault(f"{reference} vs {other}", {})[source] = counts_out
    rows = [
        [
            pair,
            source,
            str(c[pair.split(" vs ")[0]]),
            str(c[pair.split(" vs ")[1]]),
            str(c["tie"] + c["identical"]),
            f"{c['p_sign_test']:.3f}",
        ]
        for pair, by_source in summary.items()
        for source, c in by_source.items()
    ]
    table = Table(
        "Blind visual judgement of the top 5 results (one AI judge, not people)",
        ["Pair", "Queries", "First wins", "Second wins", "Ties", "Sign test p"],
        rows,
        "Ties include queries where both models returned the same five products.",
    )
    markdown = markdown_table(table)
    print(markdown)
    if args.out:
        args.out.write_text(
            json.dumps({"summary": summary, "choices": choices, "key": key}, indent=2) + "\n"
        )
        args.out.with_suffix(".md").write_text(f"### {table.title}\n\n" + markdown)
        print(f"written {args.out} (+ .md)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--out-dir", type=Path, default=Path("../../data/visual-judgement"))
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("make", help="write the comparison sheets and the key")
    build.add_argument("--dataset", type=Path, default=None, help="Kaggle catalogue")
    build.add_argument("--fashionpedia", type=Path, default=Path("../../data/fashionpedia"))
    build.add_argument("--catalogue", type=int, default=30, help="catalogue queries")
    build.add_argument("--real", type=int, default=30, help="real-photo queries")
    build.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    build.add_argument("--seed", type=int, default=7)
    build.add_argument("--cache", type=Path, default=Path("../../docs/perf/embeddings"))
    tally = commands.add_parser("score", help="count the choices against the key")
    tally.add_argument("choices", type=Path, help='JSON {"set1/c01": "A" | "B" | "tie"}')
    tally.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    return make(args) if args.command == "make" else score(args)


if __name__ == "__main__":
    raise SystemExit(main())
