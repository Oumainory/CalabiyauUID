"""活动结束前 24 小时提醒、调度校准与会话订阅。"""

import asyncio
from datetime import datetime, timedelta

from gsuid_core.aps import scheduler
from gsuid_core.logger import logger
from gsuid_core.models import Event
from gsuid_core.subscribe import gs_subscribe

from .subscribe_common import (
    hours_until,
    is_user_subscribed,
    get_all_subscribers,
    subscribe_scope_key,
    dispatch_subscribe_text,
)
from ..api.biligame_wiki import WikiError, WikiActivityItem, beijing_now, fetch_ongoing_activities
from ..database.model_activity_remind import CalabiyauActivityRemind

SUBSCRIBE_TASK_NAME = "订阅卡丘国服活动结束"
REMIND_LEAD_TIME = timedelta(hours=24)
_REMIND_JOB_PREFIX = "klbq_activity_remind_"
_PRUNE_EXPIRED_SECONDS = 7 * 86400
_HEADER = "[卡丘活动结束订阅]"
_LOG_TAG = "[卡拉彼丘·活动订阅]"

_sync_lock = asyncio.Lock()
_scheduled_items_by_end_ts: dict[int, list[WikiActivityItem]] = {}


def _activity_key(item: WikiActivityItem) -> str:
    return f"{item.title}:{int(item.start_at.timestamp())}"


def _build_reminder_body(items: list[WikiActivityItem], now: datetime) -> str:
    grouped: dict[datetime, list[WikiActivityItem]] = {}
    for item in sorted(items, key=lambda entry: (entry.end_at, entry.title)):
        grouped.setdefault(item.end_at, []).append(item)
    blocks: list[str] = []
    for end_at, group_items in sorted(grouped.items()):
        lines = ["你订阅的以下活动："]
        lines.extend(f"· {item.title}" for item in group_items)
        lines.append(f"将于 {end_at:%Y-%m-%d %H:%M}（剩余 {hours_until(end_at, now)} 小时）结束，请确认游戏进度！")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _subscribe_receipt(items: list[WikiActivityItem], now: datetime) -> str:
    lines = ["已为你开启卡拉彼丘活动结束提醒。"]
    soon = [
        item
        for item in items
        if not item.is_permanent and timedelta(0) < item.end_at - now <= REMIND_LEAD_TIME
    ]
    if soon:
        lines.extend(("", "当前已有即将结束的活动（本次订阅不补推）："))
        for item in sorted(soon, key=lambda entry: (entry.end_at, entry.title)):
            lines.append(
                f"· {item.title}（{item.end_at:%Y-%m-%d %H:%M} 结束，剩余 {hours_until(item.end_at, now)} 小时）"
            )
    return "\n".join(lines)


def _clear_jobs(keep_ids: set[str]) -> None:
    for job in scheduler.get_jobs():
        if job.id.startswith(_REMIND_JOB_PREFIX) and job.id not in keep_ids:
            scheduler.remove_job(job.id)


async def _execute_due_job(target_end_ts: int) -> None:
    now = beijing_now()
    if not await get_all_subscribers(SUBSCRIBE_TASK_NAME):
        return
    try:
        activities = await fetch_ongoing_activities(now)
    except WikiError as exc:
        logger.warning(f"{_LOG_TAG} 到点复核 Wiki 失败，使用内存活动快照：{exc}")
        activities = _scheduled_items_by_end_ts.get(target_end_ts, [])
    if activities:
        await sync_reminders_from_activities(activities, now)


async def sync_reminders_from_activities(
    activities: list[WikiActivityItem],
    now: datetime,
    *,
    allow_catchup_send: bool = True,
) -> None:
    async with _sync_lock:
        subscribers = await get_all_subscribers(SUBSCRIBE_TASK_NAME)
        if not subscribers:
            _scheduled_items_by_end_ts.clear()
            _clear_jobs(set())
            return
        timed = [item for item in activities if not item.is_permanent and now < item.end_at]
        reminded = await CalabiyauActivityRemind.get_reminded_map()
        due: list[WikiActivityItem] = []
        future: dict[int, list[WikiActivityItem]] = {}
        for item in timed:
            key = _activity_key(item)
            end_ts = int(item.end_at.timestamp())
            if reminded.get(key) == end_ts:
                continue
            if item.end_at - now <= REMIND_LEAD_TIME:
                due.append(item)
            else:
                future.setdefault(end_ts, []).append(item)
        if due and allow_catchup_send:
            if await dispatch_subscribe_text(
                subscribers,
                header=_HEADER,
                body=_build_reminder_body(due, now),
                log_tag=_LOG_TAG,
            ):
                await CalabiyauActivityRemind.mark_reminded(
                    [(_activity_key(item), int(item.end_at.timestamp())) for item in due],
                    int(now.timestamp()),
                )

        _scheduled_items_by_end_ts.clear()
        keep_ids: set[str] = set()
        for end_ts, group_items in future.items():
            _scheduled_items_by_end_ts[end_ts] = group_items
            job_id = f"{_REMIND_JOB_PREFIX}{end_ts}"
            keep_ids.add(job_id)
            scheduler.add_job(
                _execute_due_job,
                "date",
                run_date=group_items[0].end_at - REMIND_LEAD_TIME,
                id=job_id,
                replace_existing=True,
                kwargs={"target_end_ts": end_ts},
            )
        _clear_jobs(keep_ids)
        await CalabiyauActivityRemind.prune_expired(int(now.timestamp()) - _PRUNE_EXPIRED_SECONDS)


async def sync_activity_reminders() -> None:
    if not await get_all_subscribers(SUBSCRIBE_TASK_NAME):
        return
    now = beijing_now()
    try:
        activities = await fetch_ongoing_activities(now)
    except WikiError as exc:
        logger.warning(f"{_LOG_TAG} 同步活动列表失败：{exc}")
        return
    await sync_reminders_from_activities(activities, now)


async def subscribe_activity_reminder(ev: Event) -> str:
    if await is_user_subscribed(SUBSCRIBE_TASK_NAME, ev):
        return "你已订阅卡拉彼丘活动结束提醒，无需重复订阅。"
    had_subscribers = bool(await get_all_subscribers(SUBSCRIBE_TASK_NAME))
    await gs_subscribe.add_subscribe(
        "single",
        SUBSCRIBE_TASK_NAME,
        ev,
        uid=subscribe_scope_key(ev),
    )
    now = beijing_now()
    try:
        activities = await fetch_ongoing_activities(now)
    except WikiError as exc:
        logger.warning(f"{_LOG_TAG} 订阅时拉取活动列表失败：{exc}")
        activities = []
    soon = [
        item
        for item in activities
        if not item.is_permanent and timedelta(0) < item.end_at - now <= REMIND_LEAD_TIME
    ]
    if soon and not had_subscribers:
        await CalabiyauActivityRemind.mark_reminded(
            [(_activity_key(item), int(item.end_at.timestamp())) for item in soon],
            int(now.timestamp()),
        )
    await sync_reminders_from_activities(activities, now, allow_catchup_send=False)
    return _subscribe_receipt(activities, now)


async def unsubscribe_activity_reminder(ev: Event) -> str:
    if not await is_user_subscribed(SUBSCRIBE_TASK_NAME, ev):
        return "你尚未订阅卡拉彼丘活动结束提醒。"
    await gs_subscribe.delete_subscribe(
        "single",
        SUBSCRIBE_TASK_NAME,
        ev,
        uid=subscribe_scope_key(ev),
    )
    if not await get_all_subscribers(SUBSCRIBE_TASK_NAME):
        _scheduled_items_by_end_ts.clear()
        _clear_jobs(set())
    return "已取消卡拉彼丘活动结束提醒。"
