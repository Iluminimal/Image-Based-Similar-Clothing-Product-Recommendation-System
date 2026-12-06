"""Хайлтын бүртгэл (`search_logs`). Хариуг илгээсний дараа өөрийн session-оор бичнэ: хайлтыг
удаашруулахгүй, бичиж чадахгүй ч хайлт амжилттай хэвээр.
"""

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from angel.core.logging import get_logger
from angel.repositories.catalog.search_logs import SearchLogRepository

log = get_logger(__name__)


@dataclass(frozen=True)
class SearchEvent:
    """Бүртгэх зүйл бүгд энд. Зураг, хайсан үг, хэрэглэгчийн мэдээлэл ороогүй."""

    kind: str
    results: int
    duration_ms: float
    cached: bool


# Service үүнийг дуудна; хэзээ, яаж бичихийг дуудагч тал шийднэ.
RecordSearch = Callable[[SearchEvent], None]


async def write_search_event(
    sessions: async_sessionmaker[AsyncSession], event: SearchEvent
) -> None:
    try:
        async with sessions() as session, session.begin():
            SearchLogRepository(session).add(
                kind=event.kind,
                results=event.results,
                duration_ms=event.duration_ms,
                cached=event.cached,
            )
    except Exception as exc:  # статистик алдагдах нь хайлт унахаас дээр
        log.warning("search_log_failed", error=type(exc).__name__)
