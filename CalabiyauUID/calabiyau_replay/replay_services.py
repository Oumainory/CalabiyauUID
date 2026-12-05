"""对局回放下载、缓存复用与文件消息构造。"""

import asyncio
import weakref
from pathlib import Path

from gsuid_core.pool import to_thread
from gsuid_core.models import Message
from gsuid_core.segment import MessageSegment

from ..utils.api.dakanu import DakanuError
from ..utils.downloader import download_replay, find_cached_replay

_room_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()


def parse_room_id(raw_text: str) -> str | None:
    value = raw_text.strip()
    return value if value.isdigit() else None


def _lock_for(room_id: str) -> asyncio.Lock:
    lock = _room_locks.get(room_id)
    if lock is None:
        lock = asyncio.Lock()
        _room_locks[room_id] = lock
    return lock


async def ensure_replay_file(room_id: str) -> Path:
    """先检查本地缓存，再申请下载凭证并下载回放。"""
    async with _lock_for(room_id):
        cached = await to_thread(find_cached_replay)(room_id)
        if cached is not None:
            return cached
        result = await download_replay(room_id)
        if result.path is not None:
            return result.path
        if result.status_code == 429:
            raise DakanuError("回放下载过于频繁，请稍后再试。")
        if result.status_code == 404:
            raise DakanuError(f"没有找到对局 {room_id} 的回放文件，或下载链接已过期。")
        if result.status_code in {502, 503, 504}:
            raise DakanuError("战绩站暂时无法下载回放，请稍后再试。")
        raise DakanuError("下载对局回放失败，请稍后再试。")


async def build_replay_file_message(replay_path: Path) -> Message:
    return await to_thread(MessageSegment.file)(replay_path, replay_path.name)
