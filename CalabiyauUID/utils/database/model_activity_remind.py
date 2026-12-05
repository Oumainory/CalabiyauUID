"""活动结束提醒去重记录。"""

from typing import TypeVar

from sqlmodel import Field, col, select
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from gsuid_core.utils.database.base_models import BaseIDModel, with_session, with_read_session

T_ActivityRemind = TypeVar("T_ActivityRemind", bound="CalabiyauActivityRemind")


class CalabiyauActivityRemind(BaseIDModel, table=True):
    __table_args__ = {"extend_existing": True}

    activity_key: str = Field(default="", unique=True, index=True, title="活动标识")
    end_at_ts: int = Field(default=0, title="活动结束时间戳")
    reminded_at_ts: int = Field(default=0, title="提醒发送时间戳")

    @classmethod
    @with_read_session
    async def get_reminded_map(cls: type[T_ActivityRemind], session: AsyncSession) -> dict[str, int]:
        result = await session.execute(select(cls))
        return {row.activity_key: row.end_at_ts for row in result.scalars().all() if row.activity_key}

    @classmethod
    @with_session
    async def mark_reminded(
        cls: type[T_ActivityRemind],
        session: AsyncSession,
        entries: list[tuple[str, int]],
        reminded_at_ts: int,
    ) -> None:
        if not entries:
            return
        keys = [key for key, _ in entries]
        result = await session.execute(select(cls).where(col(cls.activity_key).in_(keys)))
        existing = {row.activity_key: row for row in result.scalars().all()}
        for key, end_at_ts in entries:
            if key in existing:
                existing[key].end_at_ts = end_at_ts
                existing[key].reminded_at_ts = reminded_at_ts
            else:
                session.add(cls(activity_key=key, end_at_ts=end_at_ts, reminded_at_ts=reminded_at_ts))

    @classmethod
    @with_session
    async def prune_expired(cls: type[T_ActivityRemind], session: AsyncSession, cutoff_ts: int) -> None:
        await session.execute(delete(cls).where(col(cls.end_at_ts) < cutoff_ts))
