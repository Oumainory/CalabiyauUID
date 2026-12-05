"""活动与兑换码提醒共用的会话订阅分发逻辑。"""

import asyncio
from datetime import datetime
from collections.abc import Sequence

from gsuid_core.logger import logger
from gsuid_core.models import Event, Message
from gsuid_core.segment import MessageSegment
from gsuid_core.subscribe import gs_subscribe
from gsuid_core.utils.database.models import Subscribe


def subscribe_scope_key(ev: Event) -> str:
    if ev.user_type == "group" and ev.group_id:
        return f"group:{ev.group_id}"
    return "direct"


def _rows(value: object) -> list[Subscribe]:
    if not isinstance(value, Sequence):
        return []
    return [row for row in value if isinstance(row, Subscribe)]


async def get_all_subscribers(task_name: str) -> list[Subscribe]:
    return _rows(await gs_subscribe.get_subscribe(task_name))


async def is_user_subscribed(task_name: str, ev: Event) -> bool:
    rows = _rows(
        await gs_subscribe.get_subscribe(
            task_name,
            user_id=ev.user_id,
            bot_id=ev.bot_id,
            user_type=ev.user_type,
            uid=subscribe_scope_key(ev),
        )
    )
    if ev.user_type == "group" and ev.group_id:
        return any(row.group_id == ev.group_id for row in rows)
    return bool(rows)


def hours_until(target_at: datetime, now: datetime) -> int:
    seconds = max(0.0, (target_at - now).total_seconds())
    return max(1, round(seconds / 3600))


def _dispatch_targets(subscribers: list[Subscribe]) -> list[tuple[Subscribe, list[str]]]:
    targets: list[tuple[Subscribe, list[str]]] = []
    group_index: dict[tuple[str, str, str], int] = {}
    direct_seen: set[tuple[str, str, str]] = set()
    for sub in subscribers:
        ws_id = sub.WS_BOT_ID or ""
        if sub.user_type == "group" and sub.group_id:
            key = (ws_id, sub.bot_id, sub.group_id)
            if key not in group_index:
                group_index[key] = len(targets)
                targets.append((sub, [sub.user_id] if sub.user_id else []))
            elif sub.user_id and sub.user_id not in targets[group_index[key]][1]:
                targets[group_index[key]][1].append(sub.user_id)
        else:
            key = (ws_id, sub.bot_id, sub.user_id)
            if key not in direct_seen:
                direct_seen.add(key)
                targets.append((sub, []))
    return targets


def _message(body: str, at_user_ids: list[str], header: str) -> list[Message]:
    segments: list[Message] = []
    for user_id in at_user_ids:
        segments.extend((MessageSegment.at(user_id), MessageSegment.text(" ")))
    segments.append(MessageSegment.text(f"{header}\n{body}"))
    return segments


async def dispatch_subscribe_text(
    subscribers: list[Subscribe],
    *,
    header: str,
    body: str,
    log_tag: str,
) -> bool:
    if not subscribers or not body:
        return False
    sent = False
    for index, (sub, user_ids) in enumerate(_dispatch_targets(subscribers)):
        if index:
            await asyncio.sleep(1.5)
        try:
            retcode = await sub.send(_message(body, user_ids, header))
        except (OSError, RuntimeError, TimeoutError) as exc:
            logger.warning(f"{log_tag} 推送订阅消息失败：{exc}")
            continue
        if retcode == 0:
            sent = True
    return sent
