"""随机表情抽取与角色目录解析。"""

import random
from pathlib import Path

from gsuid_core.pool import to_thread
from gsuid_core.logger import logger

from ..utils.helper.maps import resolve_role_alias, get_role_display_names
from ..utils.utils.paths import STICKER_DIR

_IMAGE_SUFFIXES = frozenset({".png", ".gif", ".jpg", ".jpeg", ".webp"})
_USAGE = "用法：kq抽表情 [角色名] 或 kq表情包 [角色名]"


def parse_sticker_query(raw_text: str) -> tuple[str, str | None]:
    tokens = raw_text.strip().split()
    if len(tokens) > 1:
        return "", _USAGE
    return (tokens[0], None) if tokens else ("", None)


def _visible(path: Path) -> bool:
    return not any(part.startswith(("_", ".")) for part in path.parts)


def _is_image(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in _IMAGE_SUFFIXES


def _images_in(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return [path for path in directory.rglob("*") if _is_image(path) and _visible(path.relative_to(directory))]


def _pick_image(query: str) -> tuple[Path | None, str | None]:
    if not STICKER_DIR.is_dir():
        return None, "表情包资源目录不存在，请发送 kq下载全部资源 后重试。"
    if not query:
        images: list[Path] = []
        for entry in STICKER_DIR.iterdir():
            if entry.name.startswith(("_", ".")):
                continue
            images.extend([entry] if _is_image(entry) else _images_in(entry))
        if not images:
            return None, "当前表情包库暂无可用表情。"
        return random.choice(images), None

    role_id = resolve_role_alias(query)
    display_names = get_role_display_names()
    role_name = display_names.get(role_id) if role_id is not None else None
    if not role_name:
        return None, f"未找到角色「{query}」，请检查角色名或先发送 kq下载全部资源。"
    role_images = _images_in(STICKER_DIR / role_name)
    if not role_images:
        return None, f"角色「{role_name}」暂无可用表情包。"
    return random.choice(role_images), None


def _read_sticker(query: str) -> tuple[bytes | None, str | None]:
    path, error = _pick_image(query)
    if error is not None or path is None:
        return None, error or "当前表情包库暂无可用表情。"
    try:
        content = path.read_bytes()
    except OSError:
        logger.exception(f"[卡拉彼丘·表情包] 读取表情包失败：{path}")
        return None, "读取表情包文件失败，请稍后再试。"
    return (content, None) if content else (None, "表情包文件异常，请稍后再试。")


async def get_random_sticker(query: str) -> tuple[bytes | None, str | None]:
    return await to_thread(_read_sticker)(query)
