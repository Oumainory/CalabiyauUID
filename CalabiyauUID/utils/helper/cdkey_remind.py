"""兑换码新增推送、临期提醒与会话订阅。"""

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
from ..api.biligame_wiki import WikiError, WikiRedeemCodeItem, beijing_now, fetch_active_redeem_codes
from ..database.model_cdkey_remind import CdkeyRemindState, CalabiyauCdkeyRemind

SUBSCRIBE_TASK_NAME = "订阅卡丘国服兑换码"
REMIND_LEAD_TIME = timedelta(hours=24)
_REMIND_JOB_PREFIX = "klbq_cdkey_remind_"
_PRUNE_EXPIRED_SECONDS = 7 * 86400
_HEADER = "[卡丘兑换码订阅]"
_LOG_TAG = "[卡拉彼丘·兑换码订阅]"

_sync_lock = asyncio.Lock()
_scheduled_codes_by_end_ts: dict[int, list[WikiRedeemCodeItem]] = {}


def format_cdkey_entry_lines(item: WikiRedeemCodeItem) -> list[str]:
    rewards = item.rewards.strip() or "奖励信息暂缺"
    expires = "长期有效" if item.is_permanent else f"有效期至 {item.expires_at:%Y-%m-%d %H:%M}"
    return [f"· 【{item.code}】（{rewards}；{expires}）"]


def format_redeem_codes_text(items: list[WikiRedeemCodeItem]) -> str:
    if not items:
        return "暂时没有可用的兑换码。"
    lines = ["[卡拉彼丘兑换码]"]
    for item in items:
        lines.extend(format_cdkey_entry_lines(item))
    return "\n".join(lines)


def _build_new_body(items: list[WikiRedeemCodeItem]) -> str:
    lines = ["发现新的卡拉彼丘兑换码："]
    for item in items:
        lines.extend(format_cdkey_entry_lines(item))
    return "\n".join(lines)


def _build_expiring_body(items: list[WikiRedeemCodeItem], now: datetime) -> str:
    groups: dict[datetime, list[WikiRedeemCodeItem]] = {}
    for item in sorted(items, key=lambda entry: (entry.expires_at, entry.code)):
        groups.setdefault(item.expires_at, []).append(item)
    blocks: list[str] = []
    for expires_at, group_items in sorted(groups.items()):
        lines = ["你订阅的以下兑换码："]
        lines.extend(f"· 【{item.code}】（内含：{item.rewards or '奖励信息暂缺'}）" for item in group_items)
        lines.append(f"将于 {expires_at:%Y-%m-%d %H:%M}（剩余 {hours_until(expires_at, now)} 小时）失效，请及时兑换！")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _clear_jobs(keep_ids: set[str]) -> None:
    for job in scheduler.get_jobs():
        if job.id.startswith(_REMIND_JOB_PREFIX) and job.id not in keep_ids:
            scheduler.remove_job(job.id)


async def _execute_due_job(target_end_ts: int) -> None:
    now = beijing_now()
    if not await get_all_subscribers(SUBSCRIBE_TASK_NAME):
        return
    try:
        codes = await fetch_active_redeem_codes(now)
    except WikiError as exc:
        logger.warning(f"{_LOG_TAG} 到点复核 Wiki 失败，使用内存兑换码快照：{exc}")
        codes = _scheduled_codes_by_end_ts.get(target_end_ts, [])
    if codes:
        await sync_cdkey_reminders_from_codes(codes, now, allow_catchup_send=True)


async def sync_cdkey_reminders_from_codes(
    codes: list[WikiRedeemCodeItem],
    now: datetime,
    *,
    allow_catchup_send: bool = True,
) -> None:
    async with _sync_lock:
        subscribers = await get_all_subscribers(SUBSCRIBE_TASK_NAME)
        if not subscribers:
            _scheduled_codes_by_end_ts.clear()
            _clear_jobs(set())
            return

        active = [item for item in codes if item.is_permanent or now < item.expires_at]
        states: dict[str, CdkeyRemindState] = await CalabiyauCdkeyRemind.get_state_map()
        new_items = [item for item in active if item.code not in states or not states[item.code].new_notified]
        new_codes = {item.code for item in new_items}
        expiring: list[WikiRedeemCodeItem] = []
        future: dict[int, list[WikiRedeemCodeItem]] = {}
        for item in active:
            if item.is_permanent:
                continue
            end_ts = int(item.expires_at.timestamp())
            state = states.get(item.code)
            if state is not None and state.expiring_notified and state.expires_at_ts == end_ts:
                continue
            if item.expires_at - now <= REMIND_LEAD_TIME:
                if item.code not in new_codes:
                    expiring.append(item)
            else:
                future.setdefault(end_ts, []).append(item)

        now_ts = int(now.timestamp())
        if allow_catchup_send and new_items:
            if await dispatch_subscribe_text(
                subscribers,
                header=_HEADER,
                body=_build_new_body(new_items),
                log_tag=_LOG_TAG,
            ):
                await CalabiyauCdkeyRemind.mark_new_notified(
                    [(item.code, int(item.expires_at.timestamp()), item.is_permanent) for item in new_items],
                    now_ts,
                )
                due_new = [
                    item
                    for item in new_items
                    if not item.is_permanent and item.expires_at - now <= REMIND_LEAD_TIME
                ]
                await CalabiyauCdkeyRemind.mark_expiring_notified(
                    [(item.code, int(item.expires_at.timestamp()), item.is_permanent) for item in due_new],
                    now_ts,
                )
        if allow_catchup_send and expiring:
            if await dispatch_subscribe_text(
                subscribers,
                header=_HEADER,
                body=_build_expiring_body(expiring, now),
                log_tag=_LOG_TAG,
            ):
                await CalabiyauCdkeyRemind.mark_expiring_notified(
                    [(item.code, int(item.expires_at.timestamp()), item.is_permanent) for item in expiring],
                    now_ts,
                )

        _scheduled_codes_by_end_ts.clear()
        keep_ids: set[str] = set()
        for end_ts, group_items in future.items():
            _scheduled_codes_by_end_ts[end_ts] = group_items
            job_id = f"{_REMIND_JOB_PREFIX}{end_ts}"
            keep_ids.add(job_id)
            scheduler.add_job(
                _execute_due_job,
                "date",
                run_date=group_items[0].expires_at - REMIND_LEAD_TIME,
                id=job_id,
                replace_existing=True,
                kwargs={"target_end_ts": end_ts},
            )
        _clear_jobs(keep_ids)
        await CalabiyauCdkeyRemind.prune_expired(now_ts - _PRUNE_EXPIRED_SECONDS)


async def sync_cdkey_reminders() -> None:
    if not await get_all_subscribers(SUBSCRIBE_TASK_NAME):
        return
    now = beijing_now()
    try:
        codes = await fetch_active_redeem_codes(now)
    except WikiError as exc:
        logger.warning(f"{_LOG_TAG} 同步兑换码列表失败：{exc}")
        return
    await sync_cdkey_reminders_from_codes(codes, now)


async def subscribe_cdkey_reminder(ev: Event) -> str:
    if await is_user_subscribed(SUBSCRIBE_TASK_NAME, ev):
        return "你已订阅卡拉彼丘兑换码提醒，无需重复订阅。"
    had_subscribers = bool(await get_all_subscribers(SUBSCRIBE_TASK_NAME))
    await gs_subscribe.add_subscribe(
        "single",
        SUBSCRIBE_TASK_NAME,
        ev,
        uid=subscribe_scope_key(ev),
    )
    now = beijing_now()
    try:
        codes = await fetch_active_redeem_codes(now)
    except WikiError as exc:
        logger.warning(f"{_LOG_TAG} 订阅时拉取兑换码失败：{exc}")
        codes = []
    if codes and not had_subscribers:
        await CalabiyauCdkeyRemind.mark_new_notified(
            [(item.code, int(item.expires_at.timestamp()), item.is_permanent) for item in codes],
            int(now.timestamp()),
        )
        due = [
            item
            for item in codes
            if not item.is_permanent and timedelta(0) < item.expires_at - now <= REMIND_LEAD_TIME
        ]
        await CalabiyauCdkeyRemind.mark_expiring_notified(
            [(item.code, int(item.expires_at.timestamp()), item.is_permanent) for item in due],
            int(now.timestamp()),
        )
    await sync_cdkey_reminders_from_codes(codes, now, allow_catchup_send=False)
    return "\n".join(["已为你开启卡拉彼丘兑换码提醒。", *format_redeem_codes_text(codes).splitlines()[1:]]) if codes else "已为你开启卡拉彼丘兑换码提醒。"


async def unsubscribe_cdkey_reminder(ev: Event) -> str:
    if not await is_user_subscribed(SUBSCRIBE_TASK_NAME, ev):
        return "你尚未订阅卡拉彼丘兑换码提醒。"
    await gs_subscribe.delete_subscribe(
        "single",
        SUBSCRIBE_TASK_NAME,
        ev,
        uid=subscribe_scope_key(ev),
    )
    if not await get_all_subscribers(SUBSCRIBE_TASK_NAME):
        _scheduled_codes_by_end_ts.clear()
        _clear_jobs(set())
    return "已取消卡拉彼丘兑换码提醒。"
