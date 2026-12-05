"""玩家活跃趋势与世界频道动态的读取和资源编排。"""

import re
import asyncio
from pathlib import Path

from gsuid_core.pool import to_thread

from ..utils.api.dakanu import BASE_URL, fetch_game_activity, fetch_chat_aggregate
from ..utils.downloader import resolve_image
from ..utils.helper.assets import image_data_uri, local_avatar_image, local_chat_emote_image
from ..utils.render.html.extra_cards import render_activity_card, render_world_chat_card

_EMOTE_RE = re.compile(r'\[style=(?:"Image"|\'Image\')\s+id=(?:"#?(\d+)"|\'#?(\d+)\')\]', re.IGNORECASE)


def _read_image_uri(path: Path) -> str:
    return image_data_uri(path.read_bytes(), path.suffix)


async def _resolve_image_uri(url: str, local_path: Path | None, semaphore: asyncio.Semaphore) -> str:
    if local_path is not None and local_path.is_file() and local_path.stat().st_size > 0:
        path = local_path
    else:
        async with semaphore:
            path = await resolve_image(url, local_path)
    if path is None:
        return ""
    return await to_thread(_read_image_uri)(path)


async def build_activity_card(range_key: str = "24h") -> bytes:
    payload = await fetch_game_activity(range_key)
    return await render_activity_card(payload)


def _recent_messages(payload: dict[str, object], limit: int = 30) -> list[dict[str, object]]:
    messages = payload.get("messages")
    if not isinstance(messages, list):
        return []
    unique: dict[tuple[str, int, str], dict[str, object]] = {}
    for item in messages:
        if not isinstance(item, dict):
            continue
        player_id = item.get("player_id")
        sent_at = item.get("sent_at")
        message = item.get("message")
        if not isinstance(player_id, (str, int)) or isinstance(player_id, bool):
            continue
        if not isinstance(sent_at, int) or isinstance(sent_at, bool) or not isinstance(message, str):
            continue
        unique.setdefault((str(player_id), sent_at, message), item)
    return sorted(unique.values(), key=lambda item: (item.get("sent_at", 0), item.get("player_id", "")))[-limit:]


async def build_world_chat_card() -> bytes:
    payload = await fetch_chat_aggregate(limit_per_channel=30)
    messages = _recent_messages(payload)
    avatar_ids: set[int] = set()
    emote_ids: set[str] = set()
    for item in messages:
        icon = item.get("icon")
        if isinstance(icon, int) and not isinstance(icon, bool) and icon > 0:
            avatar_ids.add(icon)
        raw_message = item.get("message")
        if isinstance(raw_message, str) and not raw_message.startswith("type="):
            for match in _EMOTE_RE.finditer(raw_message):
                emote_id = match.group(1) or match.group(2)
                if emote_id:
                    emote_ids.add(emote_id)

    semaphore = asyncio.Semaphore(8)
    avatar_tasks = {
        avatar_id: _resolve_image_uri(
            f"{BASE_URL}/avatars/{avatar_id}.webp",
            local_avatar_image(avatar_id),
            semaphore,
        )
        for avatar_id in avatar_ids
    }
    emote_tasks = {
        emote_id: _resolve_image_uri(
            f"{BASE_URL}/chat-emotes/{emote_id}.webp",
            local_chat_emote_image(emote_id),
            semaphore,
        )
        for emote_id in emote_ids
    }
    avatar_values, emote_values = await asyncio.gather(
        asyncio.gather(*avatar_tasks.values()),
        asyncio.gather(*emote_tasks.values()),
    )
    avatar_images = dict(zip(avatar_tasks, avatar_values, strict=True))
    emote_images = dict(zip(emote_tasks, emote_values, strict=True))
    card_payload = {**payload, "messages": messages}
    return await render_world_chat_card(card_payload, avatar_images, emote_images)
