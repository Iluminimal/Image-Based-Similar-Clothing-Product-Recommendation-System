"""Бодит гэрэл зураг дээрх хэмжилт: Fashionpedia (val 2020) зургийн хувцас бүрийг bbox-оор нь тайрч,
каталогоос хайна.

Каталогийн зураг студийн, цагаан дэвсгэртэй. Хэрэглэгчийн зураг бол хүн өмссөн, гэрэл, дэвсгэр
нь янз бүр. Fashionpedia-ийн зургууд Flickr-ийнх (CC BY 2.0 / BY-SA 2.0), хувцас бүр нь хүний
зурсан bbox, ангилалтай. Ангиллыг Kaggle-ийн article type-ийн бүлэгт буулгана (`CATEGORY_GROUPS`):
үр дүнгийн барааны article type бүлэгт нь багтвал relevant. Тайрахдаа апп-ын YOLO-ийн дүрмийг
дагана: зургийн 1%-иас бага хайрцгийг авахгүй, хайрцгийг 5%-иар томруулна (`yolo_min_area`,
`yolo_padding`).
"""

import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from angel.ml import metrics
from angel.ml.embeddings import ImageArrays
from angel.ml.localizer import Box
from angel.ml.preprocess import ResizeMode, to_clip_array
from angel.ml.yolo import pad_box

# Fashionpedia-ийн ангилал -> каталогт байгаа Kaggle article type-ууд. Cape, leg warmer-т тохирох
# бараа каталогт байхгүй тул авахгүй.
CATEGORY_GROUPS: dict[str, tuple[str, ...]] = {
    "shirt, blouse": ("Shirts", "Tops", "Tunics"),
    "top, t-shirt, sweatshirt": ("Tshirts", "Tops", "Sweatshirts", "Camisoles", "Lounge Tshirts"),
    "sweater": ("Sweaters", "Sweatshirts"),
    "cardigan": ("Sweaters", "Shrug"),
    "jacket": ("Jackets", "Blazers", "Rain Jacket", "Nehru Jackets"),
    "vest": ("Waistcoat",),
    "pants": (
        "Trousers",
        "Jeans",
        "Track Pants",
        "Leggings",
        "Jeggings",
        "Capris",
        "Lounge Pants",
        "Rain Trousers",
    ),
    "shorts": ("Shorts", "Lounge Shorts"),
    "skirt": ("Skirts",),
    "coat": ("Jackets", "Rain Jacket", "Blazers"),
    "dress": ("Dresses",),
    "jumpsuit": ("Jumpsuit", "Rompers"),
    "glasses": ("Sunglasses",),
    "hat": ("Caps", "Hat"),
    "headband, head covering, hair accessory": ("Headband", "Hair Accessory"),
    "tie": ("Ties",),
    "glove": ("Gloves",),
    "watch": ("Watches",),
    "belt": ("Belts",),
    "tights, stockings": ("Stockings", "Tights", "Leggings"),
    "sock": ("Socks",),
    "shoe": (
        "Casual Shoes",
        "Sports Shoes",
        "Formal Shoes",
        "Heels",
        "Flats",
        "Sandals",
        "Flip Flops",
        "Sports Sandals",
    ),
    "bag, wallet": (
        "Handbags",
        "Wallets",
        "Backpacks",
        "Clutches",
        "Duffel Bag",
        "Laptop Bag",
        "Messenger Bag",
        "Mobile Pouch",
        "Waist Pouch",
        "Rucksacks",
        "Tablet Sleeve",
        "Trolley Bag",
    ),
    "scarf": ("Scarves", "Stoles", "Mufflers", "Dupatta"),
    "umbrella": ("Umbrellas",),
}


@dataclass(frozen=True)
class Crop:
    file: str  # зургийн файлын нэр
    box: Box  # зургийн хэмжээнд харьцуулсан (0..1), padding-гүй
    category: str  # Fashionpedia-ийн ангилал
    license: int  # Fashionpedia-ийн `licenses`-ийн id


def select_crops(
    annotation_file: Path,
    *,
    min_area: float,
    per_category: int,
    min_crops: int,
    seed: int,
) -> list[Crop]:
    """`CATEGORY_GROUPS`-д байгаа ангиллын хайрцгууд: талбай нь зургийн `min_area`-аас багагүй.

    Ангилал бүрээс санамсаргүй `per_category` хүртэлхийг авна (даашинз, гутал зэрэг олон ангилал
    давамгайлахгүй). `min_crops`-оос цөөн хайрцагтай ангиллыг хасна."""
    data = json.loads(annotation_file.read_text(encoding="utf-8"))
    images = {image["id"]: image for image in data["images"]}
    names = {category["id"]: category["name"] for category in data["categories"]}
    found: dict[str, list[Crop]] = defaultdict(list)
    for annotation in sorted(data["annotations"], key=lambda a: a["id"]):
        name = names[annotation["category_id"]]
        if name not in CATEGORY_GROUPS or annotation.get("iscrowd"):
            continue
        image = images[annotation["image_id"]]
        width, height = image["width"], image["height"]
        x, y, w, h = annotation["bbox"]
        box = Box(
            max(0.0, x / width),
            max(0.0, y / height),
            min(1.0, (x + w) / width),
            min(1.0, (y + h) / height),
        )
        if box.x1 <= box.x0 or box.y1 <= box.y0 or box.area < min_area:
            continue
        found[name].append(Crop(image["file_name"], box, name, int(image.get("license", -1))))
    rng = np.random.default_rng(seed)
    crops: list[Crop] = []
    for name in sorted(found):
        items = found[name]
        if len(items) < min_crops:
            continue
        keep = sorted(rng.choice(len(items), min(per_category, len(items)), replace=False))
        crops.extend(items[i] for i in keep)
    return crops


def crop_array(images_dir: Path, crop: Crop, *, padding: float, mode: ResizeMode) -> ImageArrays:
    """Апп-ын YOLO-ийн хэсэг шиг: хайрцгийг томруулж тайраад 224x224 uint8 болгоно."""
    with Image.open(images_dir / crop.file) as image:
        rgb = image.convert("RGB")
    box = pad_box(crop.box, padding)
    return to_clip_array(rgb.crop(box.to_pixels(*rgb.size)), mode)


def group_matrix(categories: Sequence[str], labels: Sequence[str]) -> NDArray[np.bool_]:
    """`[i, j]` = `labels[j]` (article type) нь `categories[i]`-ийн бүлэгт багтана."""
    index = {label: j for j, label in enumerate(labels)}
    matrix = np.zeros((len(categories), len(labels)), dtype=np.bool_)
    for i, category in enumerate(categories):
        for article_type in CATEGORY_GROUPS[category]:
            if article_type in index:
                matrix[i, index[article_type]] = True
    return matrix


def group_relevance(
    crop_categories: NDArray[np.int64],
    matrix: NDArray[np.bool_],
    product_types: NDArray[np.int64],
    ranked: NDArray[np.int64],
) -> tuple[metrics.Relevance, metrics.Counts]:
    """Буцсан бараа тайрмалын бүлэгт багтах эсэх, мөн каталогт тэр бүлгийн хэдэн бараа байгаа.

    `crop_categories[q]` = q тайрмалын ангилал (`matrix`-ийн мөр), `product_types[p]` = p барааны
    article type (`matrix`-ийн багана)."""
    relevance: metrics.Relevance = matrix[crop_categories[:, None], product_types[ranked]]
    per_category = matrix[:, product_types].sum(axis=1)
    return relevance, per_category[crop_categories].astype(np.int64)
