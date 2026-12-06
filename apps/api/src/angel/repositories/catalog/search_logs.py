"""`search_logs` хүснэгтийн SQL."""

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from angel.models import SearchLog


class SearchLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, *, kind: str, results: int, duration_ms: float, cached: bool) -> None:
        self._session.add(
            SearchLog(kind=kind, results=results, duration_ms=duration_ms, cached=cached)
        )

    async def purge_created_before(self, before: datetime, limit: int) -> int:
        """Хамгийн ихдээ `limit` хуучин мөр устгаж, устгасан тоог буцаана."""
        old = select(SearchLog.id).where(SearchLog.created_at < before).limit(limit)
        removed = await self._session.execute(
            delete(SearchLog).where(SearchLog.id.in_(old)).returning(SearchLog.id)
        )
        return len(removed.all())
