"""活动数据读取、封面缓存与时间轴卡片编排。"""

import asyncio
from pathlib import Path

from gsuid_core.pool import to_thread

from ..utils.downloader import resolve_image
from ..utils.helper.assets import image_data_uri
from ..utils.api.biligame_wiki import beijing_now, fetch_ongoing_activities
from ..utils.helper.activity_remind import sync_reminders_from_activities
from ..utils.render.html.extra_cards import render_activity_timeline_card


def _read_image_uri(path: Path) -> str:
    return image_data_uri(path.read_bytes(), path.suffix)


async def _resolve_image_uri(url: str, semaphore: asyncio.Semaphore) -> str:
    if not url:
        return ""
    async with semaphore:
        path = await resolve_image(url)
    if path is None:
        return ""
    return await to_thread(_read_image_uri)(path)


async def build_event_timeline_card() -> bytes:
    now = beijing_now()
    activities = await fetch_ongoing_activities(now)
    await sync_reminders_from_activities(activities, now, allow_catchup_send=False)
    unique_images = list(dict.fromkeys(item.image_name for item in activities if item.image_name and item.image_url))
    image_urls = {
        name: next(item.image_url for item in activities if item.image_name == name and item.image_url)
        for name in unique_images
    }
    semaphore = asyncio.Semaphore(6)
    names = sorted(image_urls)
    uris = await asyncio.gather(*(_resolve_image_uri(image_urls[name], semaphore) for name in names))
    image_uris = {name: uri for name, uri in zip(names, uris, strict=True)}
    return await render_activity_timeline_card(activities, image_uris, now)
