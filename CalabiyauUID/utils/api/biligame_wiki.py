"""Biligame Wiki 的活动与兑换码公开读取接口。"""

from typing import Any
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass

import httpx

from gsuid_core.logger import logger

_API_URL = "https://wiki.biligame.com/klbq/api.php"
_ACTIVITY_REFERER = "https://wiki.biligame.com/klbq/%E6%B4%BB%E5%8A%A8"
_CDKEY_REFERER = "https://wiki.biligame.com/klbq/%E5%85%91%E6%8D%A2%E7%A0%81"
_BEIJING_TZ = timezone(timedelta(hours=8))
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


class WikiError(RuntimeError):
    """Biligame Wiki 请求或数据解析失败。"""


@dataclass(frozen=True)
class WikiActivityItem:
    title: str
    image_name: str
    image_url: str
    start_at: datetime
    end_at: datetime
    summary: str
    page_url: str
    is_permanent: bool


@dataclass(frozen=True)
class WikiRedeemCodeItem:
    code: str
    rewards: str
    expires_at: datetime
    is_permanent: bool


def beijing_now() -> datetime:
    return datetime.now(_BEIJING_TZ)


def _clean_str(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _printout(entry: Any, name: str) -> Any:
    if not isinstance(entry, dict):
        return None
    printouts = entry.get("printouts")
    values = printouts.get(name) if isinstance(printouts, dict) else None
    return values[0] if isinstance(values, list) and values else None


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, dict):
        return None
    raw_ts = value.get("timestamp")
    if isinstance(raw_ts, (int, str)) and not isinstance(raw_ts, bool):
        try:
            timestamp = int(raw_ts)
        except ValueError:
            timestamp = None
        if timestamp is not None:
            # Wiki 把北京时间作为 UTC 纪元保存，按墙上时间解释。
            return datetime.fromtimestamp(timestamp, timezone.utc).replace(tzinfo=_BEIJING_TZ)
    raw = value.get("raw")
    if isinstance(raw, str):
        parts = raw.split("/")
        if len(parts) >= 7 and all(part.isdigit() for part in parts[1:7]):
            year, month, day, hour, minute, second = (int(part) for part in parts[1:7])
            try:
                return datetime(year, month, day, hour, minute, second, tzinfo=_BEIJING_TZ)
            except ValueError:
                return None
    return None


async def _request_json(
    client: httpx.AsyncClient,
    params: dict[str, str],
    *,
    label: str,
    log_tag: str,
) -> Any:
    try:
        response = await client.get(_API_URL, params=params)
    except httpx.HTTPError as exc:
        logger.warning(f"{log_tag} 请求 Biligame Wiki 失败：{exc}")
        raise WikiError(f"获取{label}失败，请稍后再试。") from None
    if response.status_code in {429, 567}:
        raise WikiError("Wiki 查询过于频繁，请稍后再试。")
    if response.status_code in {502, 503, 504}:
        raise WikiError("Wiki 服务暂时不可用，请稍后再试。")
    if response.status_code != 200:
        logger.warning(f"{log_tag} Biligame Wiki 返回 HTTP {response.status_code}")
        raise WikiError(f"获取{label}失败，请稍后再试。")
    try:
        return response.json()
    except ValueError:
        logger.warning(f"{log_tag} Biligame Wiki 返回非 JSON 响应")
        raise WikiError(f"{label}数据格式异常，请稍后再试。") from None


def _query_results(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    query = payload.get("query")
    results = query.get("results") if isinstance(query, dict) else None
    return results if isinstance(results, dict) else {}


async def fetch_ongoing_activities(now: datetime | None = None) -> list[WikiActivityItem]:
    """读取当前进行中的活动、开始/结束时间和封面 URL。"""
    current = now.astimezone(_BEIJING_TZ) if now is not None else beijing_now()
    cutoff = (current - timedelta(days=1)).strftime("%Y-%m-%d")
    ask_query = (
        f"[[分类:活动]][[活动结束时间::≥{cutoff}]]"
        "|?活动名|?活动图片|?活动开始时间|?活动结束时间|?活动简介"
        "|sort=活动开始时间|order=asc|limit=100"
    )
    headers = {**_HEADERS, "Referer": _ACTIVITY_REFERER}
    async with httpx.AsyncClient(headers=headers, timeout=20.0, follow_redirects=True) as client:
        payload = await _request_json(
            client,
            {"action": "ask", "query": ask_query, "format": "json"},
            label="活动数据",
            log_tag="[卡拉彼丘·活动查询]",
        )
        raw_items: list[tuple[str, str, datetime, datetime, str, str]] = []
        for page_key, raw_entry in _query_results(payload).items():
            start_at = _parse_time(_printout(raw_entry, "活动开始时间"))
            end_at = _parse_time(_printout(raw_entry, "活动结束时间"))
            if start_at is None or end_at is None or not start_at <= current <= end_at:
                continue
            title = _clean_str(_printout(raw_entry, "活动名"))
            if not title:
                title = _clean_str(raw_entry.get("fulltext")) if isinstance(raw_entry, dict) else ""
            title = title or str(page_key).strip()
            if not title:
                continue
            image_name = _clean_str(_printout(raw_entry, "活动图片"))
            summary = _clean_str(_printout(raw_entry, "活动简介"))
            page_url = _clean_str(raw_entry.get("fullurl")) if isinstance(raw_entry, dict) else ""
            raw_items.append((title, image_name, start_at, end_at, summary, page_url))

        unique_images = list(dict.fromkeys(item[1] for item in raw_items if item[1]))
        image_urls: dict[str, str] = {}
        for offset in range(0, len(unique_images), 50):
            batch = unique_images[offset : offset + 50]
            info = await _request_json(
                client,
                {
                    "action": "query",
                    "titles": "|".join(f"File:{name}" for name in batch),
                    "prop": "imageinfo",
                    "iiprop": "url",
                    "format": "json",
                },
                label="活动封面",
                log_tag="[卡拉彼丘·活动查询]",
            )
            query = info.get("query") if isinstance(info, dict) else None
            pages = query.get("pages") if isinstance(query, dict) else None
            if not isinstance(pages, dict):
                continue
            for page in pages.values():
                if not isinstance(page, dict):
                    continue
                title = _clean_str(page.get("title")).split(":", 1)[-1].strip()
                imageinfo = page.get("imageinfo")
                first = imageinfo[0] if isinstance(imageinfo, list) and imageinfo else None
                url = _clean_str(first.get("url")) if isinstance(first, dict) else ""
                if title and url:
                    image_urls[title] = url

    return [
        WikiActivityItem(
            title=title,
            image_name=image_name,
            image_url=image_urls.get(image_name, ""),
            start_at=start_at,
            end_at=end_at,
            summary=summary,
            page_url=page_url,
            is_permanent=end_at.year >= 2099,
        )
        for title, image_name, start_at, end_at, summary, page_url in raw_items
    ]


async def fetch_active_redeem_codes(now: datetime | None = None) -> list[WikiRedeemCodeItem]:
    """读取当前可兑换的兑换码及其奖励与有效期。"""
    current = now.astimezone(_BEIJING_TZ) if now is not None else beijing_now()
    cutoff = (current - timedelta(days=1)).strftime("%Y-%m-%d")
    ask_query = (
        f"[[兑换码::+]][[兑换码失效时间::≥{cutoff}]]"
        "|?兑换码|?奖励内容|?兑换码失效时间"
        "|sort=兑换码失效时间|order=asc|limit=100"
    )
    headers = {**_HEADERS, "Referer": _CDKEY_REFERER}
    async with httpx.AsyncClient(headers=headers, timeout=20.0, follow_redirects=True) as client:
        payload = await _request_json(
            client,
            {"action": "ask", "query": ask_query, "format": "json"},
            label="兑换码数据",
            log_tag="[卡拉彼丘·兑换码]",
        )

    items: list[WikiRedeemCodeItem] = []
    for raw_entry in _query_results(payload).values():
        code = _clean_str(_printout(raw_entry, "兑换码"))
        expires_at = _parse_time(_printout(raw_entry, "兑换码失效时间"))
        if not code or expires_at is None or (expires_at < current and expires_at.year < 2099):
            continue
        rewards = _clean_str(_printout(raw_entry, "奖励内容"))
        items.append(
            WikiRedeemCodeItem(
                code=code,
                rewards=rewards,
                expires_at=expires_at,
                is_permanent=expires_at.year >= 2099,
            )
        )
    return sorted(items, key=lambda item: (item.is_permanent, item.expires_at, item.code))
