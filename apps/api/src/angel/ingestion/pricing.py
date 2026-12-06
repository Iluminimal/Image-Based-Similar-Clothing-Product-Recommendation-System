"""Dataset-д үнэ, нөөц байдаггүй тул энд зохиож үүсгэнэ.

Үр дүн тогтмол (deterministic): бараа бүрийн утга зөвхөн seed, source_id, ангиллаас хамаарна. Мөрийн
дараалал эсвэл хэдэн бараа ingest хийхээс хамаарахгүй. Тиймээс `--limit`-тэй болон бүтэн ажиллуулалт
ижил утга гаргана.
"""

import hashlib
import math
import random

CURRENCY = "MNT"
DEFAULT_SEED = 20240607
# Суурь үнийг доллароор бодоод төгрөгт шилжүүлэх жишиг ханш. Зөвхөн үнэ үүсгэхэд хэрэглэнэ, дэлгүүр
# зөвхөн төгрөгөөр ажиллана. `b8d4e6a1c3f2` migration ижил томьёог ашигласан.
TOGROG_PER_DOLLAR = 3.5  # мянган төгрөг

# Ердийн үнэ (бүхэл доллар). Хамгийн нарийн тохирохоос нь эхэлж хайна: article type, дараа нь sub,
# master.
_BY_ARTICLE_TYPE = {
    "Tshirts": 25, "Shirts": 42, "Jeans": 58, "Trousers": 52, "Shorts": 30, "Dresses": 65,
    "Tops": 30, "Jackets": 95, "Sweaters": 55, "Sweatshirts": 48, "Kurtas": 38, "Sarees": 85,
    "Casual Shoes": 62, "Sports Shoes": 78, "Formal Shoes": 85, "Heels": 70, "Flats": 40,
    "Sandals": 38, "Flip Flops": 18, "Watches": 120, "Handbags": 75, "Backpacks": 55,
    "Sunglasses": 60, "Wallets": 32, "Belts": 24, "Socks": 9, "Caps": 20, "Scarves": 26,
}  # fmt: skip
_BY_SUB_CATEGORY = {
    "Topwear": 36, "Bottomwear": 48, "Innerwear": 16, "Loungewear and Nightwear": 30,
    "Saree": 85, "Dress": 65, "Shoes": 62, "Sandal": 38, "Flip Flops": 18, "Watches": 120,
    "Bags": 65, "Jewellery": 45, "Eyewear": 60, "Wallets": 32, "Belts": 24, "Socks": 9,
    "Headwear": 20, "Scarves": 26, "Ties": 22, "Gloves": 18, "Accessories": 28,
}  # fmt: skip
_BY_MASTER_CATEGORY = {"Apparel": 40, "Footwear": 60, "Accessories": 30}
_FALLBACK_BASE = 35

OUT_OF_STOCK_RATE = 0.08
MAX_STOCK = 120


def base_price_dollars(article_type: str, sub_category: str, master_category: str) -> int:
    return (
        _BY_ARTICLE_TYPE.get(article_type)
        or _BY_SUB_CATEGORY.get(sub_category)
        or _BY_MASTER_CATEGORY.get(master_category)
        or _FALLBACK_BASE
    )


def generate_price_and_stock(
    source_id: int,
    *,
    article_type: str,
    sub_category: str,
    master_category: str,
    seed: int = DEFAULT_SEED,
) -> tuple[int, int]:
    """`(price_cents, stock_quantity)` буцаана. Үнэ бага нэгжээр (төгрөг x 100) ба `…900 ₮`-өөр
    төгсөнө (жишээ нь 84,900 ₮); бүтээгдэхүүний ~8% дууссан."""
    digest = hashlib.sha256(f"{seed}:{source_id}".encode()).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))  # noqa: S311 - аюулгүй байдалтай холбоогүй
    base = base_price_dollars(article_type, sub_category, master_category)
    factor = min(3.0, max(0.4, math.exp(rng.gauss(0.0, 0.35))))
    dollars = max(5, round(base * factor))
    thousands = max(10, int(dollars * TOGROG_PER_DOLLAR + 0.5))
    price_cents = (thousands * 1000 - 100) * 100
    if rng.random() < OUT_OF_STOCK_RATE:
        return price_cents, 0
    return price_cents, min(MAX_STOCK, 1 + int(rng.expovariate(1 / 25)))
