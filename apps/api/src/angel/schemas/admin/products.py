from datetime import datetime
from typing import Annotated, Literal

from fastapi import UploadFile
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from angel.schemas.catalog.product import ProductImage

Gender = Literal["Men", "Women", "Boys", "Girls", "Unisex"]
Season = Literal["Fall", "Spring", "Summer", "Winter"]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
# Дээд тал нь ₮10,000,000: дэлгүүрийн ямар ч барааны үнээс хамаагүй өндөр, харин тэг илүү бичсэн
# алдааг барих хэмжээнд бага.
PriceCents = Annotated[
    int, Field(ge=0, le=1_000_000_000, description="Price in minor units (togrog x 100).")
]
StockQuantity = Annotated[int, Field(ge=0, le=100_000)]
Year = Annotated[int, Field(ge=1900, le=2100)]


class AdminCategory(BaseModel):
    """Article type; бараа эдгээрийн аль нэгэнд ангилагдана."""

    id: int
    path: str
    master_category: str
    sub_category: str
    article_type: str


class ProductFields(BaseModel):
    name: ProductName
    category_id: int
    gender: Gender
    base_colour: ShortText | None = None
    season: Season | None = None
    usage: ShortText | None = None
    year: Year | None = None
    price_cents: PriceCents
    stock_quantity: StockQuantity = 0


ConfirmUnusualPhoto = Annotated[
    bool,
    Field(description="Save the photo even though it looks unlike anything in the catalogue"),
]


class AdminProductCreateForm(ProductFields):
    """Multipart form: барааны зураг болон дэлгэрэнгүй мэдээлэл. Зургаас thumbnail-ууд болон visual
    search-д эрэмбэлэхэд хэрэглэх embedding үүсгэнэ."""

    file: Annotated[UploadFile, Field(description="JPEG, PNG or WebP, up to 8 MB")]
    is_active: bool = True
    confirm_unusual_photo: ConfirmUnusualPhoto = False


class AdminProductUpdate(BaseModel):
    """Зөвхөн илгээсэн талбарууд өөрчлөгдөнө. `null` илгээвэл заавал биш талбар цэвэрлэгдэнэ."""

    model_config = ConfigDict(extra="forbid")

    name: ProductName | None = None
    category_id: int | None = None
    gender: Gender | None = None
    base_colour: ShortText | None = None
    season: Season | None = None
    usage: ShortText | None = None
    year: Year | None = None
    price_cents: PriceCents | None = None
    # Агуулахад тоолсон тоо. Зөвхөн тоолсон үед илгээнэ: зарах боломжтой тоог сервер
    # захиалагдсан, илгээгээгүй тоог хасаж бодно.
    on_hand: StockQuantity | None = None


class AdminProductImageForm(BaseModel):
    file: Annotated[UploadFile, Field(description="JPEG, PNG or WebP, up to 8 MB")]
    confirm_unusual_photo: ConfirmUnusualPhoto = False


AdminStatusFilter = Literal["all", "active", "inactive"]
AdminStockFilter = Literal["all", "low", "out"]
AdminSortKey = Literal["newest", "price_asc", "price_desc", "stock_asc"]


class AdminProductListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: Annotated[str | None, Field(min_length=1, max_length=200, description="Name or id")] = None
    status: AdminStatusFilter = "all"
    # "low": нөөцөд байгаа ч дуусах дөхсөн (LOW_STOCK_THRESHOLD-ийг үз); "out": огт үлдээгүй.
    stock: AdminStockFilter = "all"
    category_id: int | None = None
    sort: AdminSortKey = "newest"
    page: Annotated[int, Field(ge=1, le=10_000)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 25


class AdminProductOut(BaseModel):
    id: int
    slug: str
    name: str
    category_id: int
    gender: str
    master_category: str
    sub_category: str
    article_type: str
    base_colour: str | None
    season: str | None
    usage: str | None
    year: int | None
    price_cents: int
    currency: str
    # Зарах боломжтой; захиалагдсан, илгээгээгүй; агуулахад байгаа (эхний хоёрын нийлбэр).
    stock_quantity: int
    committed: int
    on_hand: int
    is_active: bool
    # Өмнө нь захиалагдсан эсэх: захиалагдсан барааг устгах боломжгүй.
    ordered: bool
    # Гараар нэмсэн бараанд NULL; импортолсон бараанд dataset-ийн id.
    source_id: int | None
    embedding_version: str
    image: ProductImage
    created_at: datetime
    updated_at: datetime


class ProductStatusCounts(BaseModel):
    """Жагсаалтын таб бүрийн тоо (хайлт ба бусад шүүлтүүр үйлчилсэн)."""

    all: int
    active: int
    inactive: int


class AdminProductPage(BaseModel):
    items: list[AdminProductOut]
    status_counts: ProductStatusCounts
    total: int
    page: int
    page_size: int
    pages: int
