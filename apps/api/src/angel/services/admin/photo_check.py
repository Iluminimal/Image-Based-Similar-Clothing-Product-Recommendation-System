"""Агуулахын ажилтны оруулсан зураг барааны зураг шиг харагдаж байна уу?

Файлын шалгалт зөвхөн төрөл, хэмжээ, уншигдах эсэхийг хардаг тул ямар ч зургаас бараа үүсч, дараа нь
зургаар хайлтад гарч ирнэ. Энд зургийн embedding-ийг каталогийн хамгийн ойр барааныхтай харьцуулна.
Төстэй байдал бага бол ажилтнаас баталгаажуулахыг асууна. **Хориглохгүй**: шинэ төрлийн жинхэнэ
бараа ч каталогтой төстэй биш байж болно.

Босгыг `scripts/evaluate_upload_check.py` хэмжсэн (`docs/admin.md`).
"""

from collections.abc import Sequence
from dataclasses import dataclass

# Хэдэн хамгийн ойр барааны төстэй байдлыг дундажлах вэ.
NEIGHBOURS = 5


@dataclass(frozen=True)
class PhotoCheck:
    #: Хамгийн ойр барааны төстэй байдлын дундаж (cosine).
    similarity: float
    #: Энэ утгаас бага бол баталгаажуулалт хэрэгтэй.
    threshold: float

    @property
    def unusual(self) -> bool:
        return self.similarity < self.threshold


def judge(similarities: Sequence[float], threshold: float) -> PhotoCheck | None:
    """`similarities` нь хамгийн ойр барааныхууд. Харьцуулах бараа хүрэлцэхгүй бол дүгнэхгүй."""
    if threshold <= 0 or len(similarities) < NEIGHBOURS:
        return None
    nearest = sorted(similarities, reverse=True)[:NEIGHBOURS]
    return PhotoCheck(similarity=sum(nearest) / NEIGHBOURS, threshold=threshold)
