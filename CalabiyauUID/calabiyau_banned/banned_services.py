"""封神榜公开名单与 UID/昵称检索。"""

from ..utils.api.dakanu import DakanuError, fetch_banned_players
from ..utils.render.html.extra_cards import render_banned_card

_DEFAULT_LIMIT = 21


async def build_banned_card(query: str = "") -> bytes:
    cleaned = query.strip()
    payload = await fetch_banned_players(offset=0, limit=_DEFAULT_LIMIT, query=cleaned)
    entries = payload.get("entries")
    if not isinstance(entries, list):
        raise DakanuError("封神榜数据格式异常，请稍后再试。")
    if cleaned.isdigit():
        entries = [
            entry
            for entry in entries
            if isinstance(entry, dict) and str(entry.get("playerId", "")) == cleaned
        ]
        if not entries:
            raise DakanuError(f"未查询到 UID {cleaned} 的封禁记录。")
        payload = {**payload, "entries": entries, "total": len(entries)}
    elif cleaned and not entries:
        raise DakanuError(f"未查询到昵称包含「{cleaned}」的封禁记录。")
    return await render_banned_card(payload, query=cleaned)
