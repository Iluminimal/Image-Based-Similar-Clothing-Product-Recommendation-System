from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    Identity,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from angel.db.base import Base

# Хэрэглэгчийн өөрөө хийсэн хайлтын төрлүүд. `similar` нь барааны хуудас дээр үгээр тодруулсан нь.
SEARCH_KINDS = ("image", "garments", "text", "hybrid", "similar")


class SearchLog(Base):
    """Хийсэн хайлт бүрийн тоон мэдээлэл: ямар төрөл, хэдэн үр дүн, хэр удсан.

    **Хэн, юу хайсныг хадгалахгүй:** зураг, хайсан үг, хэрэглэгч, IP хаягийн багана байхгүй."""

    __tablename__ = "search_logs"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('image', 'garments', 'text', 'hybrid', 'similar')", name="kind_valid"
        ),
        Index("ix_search_logs_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    # `garments` хайлтад бүх хувцасны үр дүнгийн нийлбэр.
    results: Mapped[int] = mapped_column(Integer)
    duration_ms: Mapped[float] = mapped_column(Float)
    # API-ийн хариуны `cached`-тай ижил: үгийн embedding эсвэл бэлэн жагсаалтыг Redis-ээс авсан.
    cached: Mapped[bool]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
