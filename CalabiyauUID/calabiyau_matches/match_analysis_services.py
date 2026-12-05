"""回放统计对局分析卡片的局号解析与数据编排。"""

from ..utils.api.dakanu import fetch_match_statistics
from ..utils.render.html.extra_cards import render_match_analysis_card


def parse_analysis_room_id(raw_text: str) -> str | None:
    value = raw_text.strip()
    if not value.isdigit():
        return None
    return value


async def build_match_analysis_card(room_id: str, *, region: str = "cn") -> bytes:
    payload = await fetch_match_statistics(room_id, region=region)
    return await render_match_analysis_card(payload, room_id)
