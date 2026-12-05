"""地图 ID 与站点地图信息的对应关系。"""

import json
from pathlib import Path
from dataclasses import dataclass

from ..utils.paths import RESOURCE_DIR


@dataclass(frozen=True)
class MapInfo:
    slug: str
    name: str
    mode: str


_MAPS: tuple[MapInfo, ...] = (
    MapInfo("map-01", "404基地", "爆破模式"),
    MapInfo("map-02", "88区", "爆破模式"),
    MapInfo("map-03", "欧拉港口", "爆破模式"),
    MapInfo("map-04", "风曳镇", "爆破模式"),
    MapInfo("map-05", "空间实验室", "爆破模式"),
    MapInfo("map-06", "柯西街区", "爆破模式"),
    MapInfo("map-07", "科斯迷特", "爆破模式"),
    MapInfo("map-08", "2号仓库", "团竞模式"),
    MapInfo("map-09", "鹿鹿潮玩区", "团竞模式"),
    MapInfo("map-10", "水下发电厂", "团竞模式"),
    MapInfo("map-11", "码头小镇", "团竞模式"),
    MapInfo("map-12", "花明弓道馆", "团竞模式"),
    MapInfo("map-13", "离境区", "推车模式"),
    MapInfo("map-14", "亚克萨工厂", "推车模式"),
    MapInfo("map-15", "簌雪东区", "推车模式"),
    MapInfo("map-16", "洛希街区", "晶源感染"),
    MapInfo("map-17", "迦纳古城", "晶源感染"),
    MapInfo("map-18", "极地研究所", "晶源感染"),
    MapInfo("map-19", "奥卡努斯", "爆破模式"),
    MapInfo("map-20", "莱布伦城", "爆破模式"),
)

_MAP_BY_SLUG: dict[str, MapInfo] = {map_info.slug: map_info for map_info in _MAPS}
_EXPLICIT_MAP_SLUGS: dict[int, str] = {
    200: "map-01",
    201: "map-02",
    202: "map-03",
    203: "map-05",
    204: "map-04",
    205: "map-06",
    206: "map-07",
    207: "map-19",
    208: "map-20",
    11001: "map-16",
    11002: "map-17",
    11003: "map-18",
    11004: "map-05",
    11005: "map-03",
    11006: "map-18",
}
_MODE_NAMES: dict[int, str] = {
    1: "团竞模式",
    2: "爆破模式",
    3: "推车模式",
    4: "晶源感染",
    5: "晶源感染",
    9: "晶源感染",
    30: "团竞模式",
}
_MAPS_JSON_PATH = RESOURCE_DIR / "maps.json"
_resource_config: dict[str, object] | None = None
_resource_config_path: Path | None = None
_resource_config_mtime_ns: int | None = None


def reload_maps_data(path: Path | None = None) -> bool:
    """读取资源仓库中的地图和角色配置；缺失时继续使用内置基础映射。"""
    global _resource_config, _resource_config_path, _resource_config_mtime_ns
    target = path if path is not None else _MAPS_JSON_PATH
    try:
        stat_result = target.stat()
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _resource_config = None
        _resource_config_path = target
        _resource_config_mtime_ns = None
        return False
    if not isinstance(payload, dict):
        _resource_config = None
        _resource_config_path = target
        _resource_config_mtime_ns = stat_result.st_mtime_ns
        return False
    _resource_config = payload
    _resource_config_path = target
    _resource_config_mtime_ns = stat_result.st_mtime_ns
    return True


def _maps_config() -> dict[str, object] | None:
    global _resource_config, _resource_config_mtime_ns
    target = _resource_config_path if _resource_config_path is not None else _MAPS_JSON_PATH
    try:
        mtime_ns = target.stat().st_mtime_ns
    except OSError:
        _resource_config = None
        _resource_config_mtime_ns = None
        return None
    if mtime_ns != _resource_config_mtime_ns:
        reload_maps_data(target)
    return _resource_config


def _int_key(mapping: object, key: int) -> object | None:
    if not isinstance(mapping, dict):
        return None
    value = mapping.get(str(key))
    if value is None:
        value = mapping.get(key)
    return value


def _resource_map(map_id: int, config: dict[str, object]) -> MapInfo | None:
    maps = config.get("maps")
    if not isinstance(maps, list):
        return None
    by_slug: dict[str, MapInfo] = {}
    for item in maps:
        if not isinstance(item, dict):
            continue
        slug, name, mode = item.get("slug"), item.get("name"), item.get("mode")
        if isinstance(slug, str) and isinstance(name, str) and isinstance(mode, str):
            by_slug[slug] = MapInfo(slug, name, mode)

    slug = _int_key(config.get("explicit_map_slugs"), map_id)
    base_map = by_slug.get(slug) if isinstance(slug, str) else None
    if base_map is None and map_id > 0:
        mode_names = _int_key(config.get("mode_names"), map_id // 100)
        if isinstance(mode_names, str):
            mode_maps = [item for item in by_slug.values() if item.mode == mode_names]
            if mode_maps:
                base_map = mode_maps[(map_id % 100 - 1) % len(mode_maps)]

    explicit_name = _int_key(config.get("explicit_map_names"), map_id)
    if isinstance(explicit_name, str) and explicit_name:
        if base_map is None:
            return MapInfo("", explicit_name, "")
        if base_map.name != explicit_name:
            return MapInfo(base_map.slug, explicit_name, base_map.mode)
    return base_map


def resolve_map(map_id: int) -> MapInfo | None:
    """按站点规则解析地图；无法识别时返回 None。"""
    config = _maps_config()
    if config is not None:
        result = _resource_map(map_id, config)
        if result is not None:
            return result
    if map_id in _EXPLICIT_MAP_SLUGS:
        slug = _EXPLICIT_MAP_SLUGS[map_id]
        if slug in _MAP_BY_SLUG:
            return _MAP_BY_SLUG[slug]
        return None

    mode_code = map_id // 100
    if mode_code not in _MODE_NAMES:
        return None
    mode_name = _MODE_NAMES[mode_code]
    mode_maps = [map_info for map_info in _MAPS if map_info.mode == mode_name]
    if not mode_maps:
        return None
    index = (map_id % 100 - 1) % len(mode_maps)
    return mode_maps[index]


def get_role_display_names() -> dict[int, str]:
    """读取资源配置中的正式角色名，供角色名查询和表情目录匹配使用。"""
    config = _maps_config()
    raw_names = config.get("role_names") if config is not None else None
    if not isinstance(raw_names, dict):
        return {}
    result: dict[int, str] = {}
    for raw_role_id, raw_values in raw_names.items():
        try:
            role_id = int(raw_role_id)
        except (TypeError, ValueError):
            continue
        names = raw_values if isinstance(raw_values, list) else [raw_values]
        for name in names:
            if isinstance(name, str) and name.strip():
                result[role_id] = name.strip()
                break
    return result


def resolve_role_alias(query: str) -> int | None:
    """按资源配置中的角色名或别名解析角色 ID。"""
    normalized = "".join(query.split()).replace("·", "").replace("•", "").casefold()
    if not normalized:
        return None
    config = _maps_config()
    raw_names = config.get("role_names") if config is not None else None
    if not isinstance(raw_names, dict):
        return None
    for raw_role_id, raw_values in raw_names.items():
        try:
            role_id = int(raw_role_id)
        except (TypeError, ValueError):
            continue
        names = raw_values if isinstance(raw_values, list) else [raw_values]
        for raw_name in names:
            if not isinstance(raw_name, str):
                continue
            name = raw_name.strip()
            variants = [name]
            if "·" in name:
                variants.append(name.split("·", 1)[0].strip())
            if any(
                normalized == "".join(value.split()).replace("·", "").replace("•", "").casefold()
                for value in variants
            ):
                return role_id
    return None
