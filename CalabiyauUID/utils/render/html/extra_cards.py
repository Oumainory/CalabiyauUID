"""新增社区、活动、封神榜与对局分析卡片。"""

import re
import html
from pathlib import Path
from datetime import datetime

from gsuid_core.utils.html_render import render_html_to_bytes

from ...helper.assets import image_data_uri
from ...api.biligame_wiki import WikiActivityItem
from ...render.html.summary_card import tier_label

_FOOTER = "Created &amp; Power by GsCore &amp; Design by Oumainory &amp; Data by 白泉幽奈"
_EMOTE_RE = re.compile(r'\[style=(?:"Image"|\'Image\')\s+id=(?:"#?(\d+)"|\'#?(\d+)\')\]', re.IGNORECASE)
_KV_RE = re.compile(r"(?:^|,)([A-Za-z][A-Za-z0-9_]*)=([\s\S]*?)(?=,[A-Za-z][A-Za-z0-9_]*=|$)")
_GAME_BG_PATH = Path(__file__).resolve().parents[3] / "calabiyau_help" / "texture2d" / "bg.jpg"
_GAME_BG_URI: str | None = None


def _game_background_uri() -> str:
    global _GAME_BG_URI
    if _GAME_BG_URI is None and _GAME_BG_PATH.is_file():
        _GAME_BG_URI = image_data_uri(_GAME_BG_PATH.read_bytes(), _GAME_BG_PATH.suffix)
    return _GAME_BG_URI or ""


def _escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def _int(value: object, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _float(value: object, default: float = 0.0) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def _optional_count(value: object) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}"
    return "—"


def _document(title: str, subtitle: str, content: str, *, width: int = 860) -> str:
    game_bg = _game_background_uri()
    art_layer = f"url('{_escape(game_bg)}'), " if game_bg else ""
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:{width}px;background:#080d16;color:#edf2f8;font-family:"MiSans","Microsoft YaHei",sans-serif}}
.page{{position:relative;overflow:hidden;padding:25px;background:
linear-gradient(95deg,rgba(7,12,20,.96) 0%,rgba(8,14,24,.86) 63%,rgba(8,14,24,.77) 100%),
{art_layer}radial-gradient(ellipse at 82% 0%,rgba(50,95,145,.30),transparent 42%),
linear-gradient(135deg,#101a28 0%,#080d16 65%,#111724 100%);background-size:cover;background-position:center 22%;}}
.page:before{{content:"";position:absolute;inset:0;pointer-events:none;opacity:.18;background:
repeating-linear-gradient(135deg,transparent 0 17px,rgba(160,190,220,.055) 18px 19px)}}
.page>*{{position:relative}}
.header{{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;padding:6px 3px 18px;border-bottom:1px solid rgba(164,194,226,.22)}}
.title{{font-size:25px;font-weight:750;letter-spacing:1px;color:#f3f6fb}}
.subtitle{{margin-top:7px;color:#aebbd0;font-size:12px}}
.stamp{{padding:6px 10px;border:1px solid rgba(111,184,232,.35);border-radius:5px;color:#96d6ff;font-size:10px;letter-spacing:1px}}
.content{{padding-top:17px}}
.footer{{padding-top:16px;text-align:center;color:#8390a4;font-size:10px}}
.panel{{border:1px solid rgba(165,190,218,.18);border-radius:9px;background:rgba(17,27,41,.80);box-shadow:0 10px 25px rgba(0,0,0,.20)}}
.muted{{color:#9aa9be}}
.empty{{padding:40px 20px;text-align:center;color:#9aa9be}}
</style></head><body><main class="page"><header class="header"><div><div class="title">{_escape(title)}</div><div class="subtitle">{_escape(subtitle)}</div></div><div class="stamp">CALABIYAU · DATA</div></header><section class="content">{content}</section><footer class="footer">{_FOOTER}</footer></main></body></html>"""


async def render_activity_timeline_card(
    activities: list[WikiActivityItem],
    image_uris: dict[str, str],
    now: datetime,
) -> bytes:
    rows: list[str] = []
    for index, item in enumerate(activities, start=1):
        image_uri = image_uris.get(item.image_name, "")
        cover = f'<img class="cover" src="{_escape(image_uri)}" alt="">' if image_uri else '<div class="cover blank"></div>'
        end_text = "常驻活动" if item.is_permanent else item.end_at.strftime("%m-%d %H:%M")
        summary = f'<div class="summary">{_escape(item.summary)}</div>' if item.summary else ""
        page_link = (
            f'<a href="{_escape(item.page_url)}">查看活动详情 ↗</a>'
            if item.page_url.startswith("https://wiki.biligame.com/")
            else ""
        )
        rows.append(
            f'<article class="activity panel"><div class="index">{index:02}</div>{cover}'
            f'<div class="details"><div class="activity-title">{_escape(item.title)}</div>'
            f'<div class="dates">{item.start_at:%Y-%m-%d %H:%M}　—　{end_text}</div>{summary}{page_link}</div>'
            f'<div class="rail"><i></i><span>进行中</span></div></article>'
        )
    body = "".join(rows) if rows else '<div class="panel empty">当前暂无进行中的活动</div>'
    content = f"""<style>
.timeline{{display:grid;gap:12px}}.activity{{position:relative;display:grid;grid-template-columns:34px 155px 1fr 72px;gap:14px;align-items:center;padding:12px}}
.index{{font:700 12px monospace;color:#69b9ed;text-align:center}}.cover{{width:155px;height:90px;object-fit:cover;border-radius:5px;background:#111b2a}}
.cover.blank{{border:1px solid rgba(255,255,255,.08);background:linear-gradient(135deg,#23384b,#111927)}}
.details{{min-width:0}}.activity-title{{font-size:17px;font-weight:700}}.dates{{margin-top:8px;color:#9fc4dd;font-size:11px}}
.summary{{margin-top:8px;color:#b5c0cf;font-size:11px;line-height:1.5}}.details a{{display:inline-block;margin-top:8px;color:#73c8ff;font-size:10px;text-decoration:none}}
.rail{{display:flex;align-items:center;gap:7px;color:#8be0c0;font-size:10px}}.rail i{{width:7px;height:7px;border-radius:50%;background:#71d6af;box-shadow:0 0 10px #71d6af}}
</style><div class="timeline">{body}</div>"""
    return await render_html_to_bytes(_document("卡丘活动时间轴", f"当前进行中活动 · 更新于 {now:%Y-%m-%d %H:%M}", content))


async def render_activity_card(payload: dict[str, object]) -> bytes:
    points_raw = payload.get("points")
    points = [
        (item.get("at"), _float(item.get("index")))
        for item in points_raw
        if isinstance(item, dict) and isinstance(item.get("at"), int)
    ] if isinstance(points_raw, list) else []
    estimate = payload.get("estimate") if isinstance(payload.get("estimate"), dict) else {}
    estimate_points = estimate.get("points") if isinstance(estimate, dict) else []
    latest_estimate = estimate_points[-1] if isinstance(estimate_points, list) and estimate_points and isinstance(estimate_points[-1], dict) else {}
    daily = _optional_count(latest_estimate.get("daily")) if isinstance(latest_estimate, dict) else "—"
    active30 = _optional_count(latest_estimate.get("active30d")) if isinstance(latest_estimate, dict) else "—"
    region = _escape(payload.get("region", "CN")).upper()
    range_label = _escape(payload.get("range", "24h"))

    chart = '<div class="no-points">暂无活跃趋势采样</div>'
    if points:
        width, height, pad = 760, 190, 18
        values = [value for _, value in points]
        min_value, max_value = min(values), max(values)
        span = max(1.0, max_value - min_value)
        coords = []
        for index, (_, value) in enumerate(points):
            x = pad + (width - 2 * pad) * index / max(1, len(points) - 1)
            y = height - pad - (height - 2 * pad) * (value - min_value) / span
            coords.append((x, y, value))
        polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in coords)
        circles = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" />' for x, y, _ in coords)
        labels = "".join(
            f'<text x="{x:.1f}" y="{height - 1}" text-anchor="middle">{datetime.fromtimestamp(at):%m-%d %H:%M}</text>'
            for index, (at, _) in enumerate(points)
            if index in {0, len(points) // 2, len(points) - 1}
        )
        chart = (
            f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none"><defs>'
            '<linearGradient id="area" x1="0" x2="0" y1="0" y2="1">'
            '<stop offset="0" stop-color="#47b9f0" stop-opacity=".30"/>'
            '<stop offset="1" stop-color="#47b9f0" stop-opacity="0"/></linearGradient></defs>'
            f'<polygon points="{pad},{height-pad} {polyline} {width-pad},{height-pad}" fill="url(#area)"/>'
            f'<polyline points="{polyline}" fill="none" stroke="#62c7f5" stroke-width="2.5"/>'
            f'<g fill="#d4f4ff">{circles}</g><g fill="#92a3b8" font-size="9">{labels}</g></svg>'
        )
    last_value = points[-1][1] if points else 0
    mean_value = sum(value for _, value in points) / len(points) if points else 0
    content = f"""<style>
.metrics{{display:grid;grid-template-columns:repeat(3,1fr);gap:11px;margin-bottom:13px}}.metric{{padding:14px 16px}}
.metric label{{display:block;color:#92a4bb;font-size:10px}}.metric b{{display:block;margin-top:7px;font-size:22px;color:#f0f5fb}}
.chart-panel{{padding:17px 18px}}.chart-title{{display:flex;justify-content:space-between;margin-bottom:12px;color:#b6c7da;font-size:11px}}
svg{{display:block;width:100%;height:210px;overflow:visible}}.no-points{{padding:70px 0;text-align:center;color:#9aa9be}}
</style><div class="metrics"><div class="metric panel"><label>当前活跃估算</label><b>{daily}</b></div>
<div class="metric panel"><label>近 30 日活跃</label><b>{active30}</b></div>
<div class="metric panel"><label>活跃指数 · 最新 / 均值</label><b>{last_value:.1f} / {mean_value:.1f}</b></div></div>
<div class="chart-panel panel"><div class="chart-title"><span>{region} · {range_label} 玩家活跃趋势</span>
<span class="muted">样本点 {len(points)}</span></div>{chart}</div>"""
    updated = payload.get("updatedAt")
    updated_text = datetime.fromtimestamp(updated).strftime("%Y-%m-%d %H:%M") if isinstance(updated, int) else "未知"
    return await render_html_to_bytes(_document("玩家活跃图", f"Dakanu 聚合统计 · 更新于 {updated_text}", content))


async def render_world_chat_card(
    payload: dict[str, object],
    avatar_images: dict[int, str] | None = None,
    emote_images: dict[str, str] | None = None,
) -> bytes:
    avatar_images = avatar_images or {}
    emote_images = emote_images or {}
    messages = payload.get("messages")
    records = [item for item in messages if isinstance(item, dict)] if isinstance(messages, list) else []
    records.sort(key=lambda item: _int(item.get("sent_at")), reverse=True)
    rows: list[str] = []
    for item in records[:30]:
        nick = _escape(item.get("nick") or "未知玩家")
        channel = _int(item.get("channel"))
        sent_at = _int(item.get("sent_at"))
        icon = _int(item.get("icon"))
        avatar = avatar_images.get(icon, "")
        avatar_html = f'<img src="{_escape(avatar)}" alt="">' if avatar else f'<b>{nick[:1]}</b>'
        raw_message = str(item.get("message", ""))
        fields = {match.group(1): match.group(2).strip() for match in _KV_RE.finditer(raw_message)} if raw_message.startswith("type=") else {}
        card_type = fields.get("type")
        if card_type == "1":
            message = f'<span class="shared">分享玩家名片</span> {_escape(fields.get("title") or "")}'
        elif card_type == "2":
            kind = "排位组队" if fields.get("modeType") == "2" else "常规组队" if fields.get("modeType") == "1" else "组队招募"
            status = " · 招募中" if fields.get("status") == "1" else " · 已结束" if fields.get("status") == "0" else ""
            message = f'<span class="shared">{kind}{status}</span> {_escape(fields.get("title") or "")}'
        elif card_type == "4":
            message = f'<span class="shared">战队动态</span> {_escape(fields.get("clanName") or fields.get("ClanName") or "未命名战队")}'
        else:
            chunks: list[str] = []
            cursor = 0
            for match in _EMOTE_RE.finditer(raw_message):
                chunks.append(_escape(raw_message[cursor:match.start()]))
                emote_id = match.group(1) or match.group(2) or ""
                uri = emote_images.get(emote_id, "")
                chunks.append(
                    f'<img class="emote" src="{_escape(uri)}" alt="表情 {emote_id}">'
                    if uri
                    else f'<span class="muted">[表情 {emote_id}]</span>'
                )
                cursor = match.end()
            chunks.append(_escape(raw_message[cursor:]))
            message = "".join(chunks) or "<span class=\"muted\">（空消息）</span>"
        rows.append(
            f'<article class="chat"><div class="avatar">{avatar_html}</div><div class="chat-body">'
            f'<div class="chat-head"><b>{nick}</b><span>#{channel} 频道 · {datetime.fromtimestamp(sent_at):%H:%M}</span></div>'
            f'<div class="message">{message}</div></div></article>'
        )
    body = "".join(rows) if rows else '<div class="panel empty">当前没有可展示的世界频道消息</div>'
    scope = payload.get("scope") if isinstance(payload.get("scope"), dict) else {}
    active = _int(scope.get("active_channels")) if isinstance(scope, dict) else 0
    total = _int(scope.get("channel_count")) if isinstance(scope, dict) else 0
    content = f"""<style>
.chat-list{{display:grid;gap:8px}}.chat{{display:grid;grid-template-columns:40px 1fr;gap:11px;padding:11px 13px;border:1px solid rgba(165,190,218,.14);border-radius:8px;background:rgba(18,29,44,.78)}}
.avatar{{width:40px;height:40px;overflow:hidden;border-radius:7px;background:#24384a;display:flex;align-items:center;justify-content:center;color:#c4e9fb}}
.avatar img{{width:100%;height:100%;object-fit:cover}}.chat-body{{min-width:0}}.chat-head{{display:flex;align-items:center;gap:10px;font-size:11px}}
.chat-head span{{color:#8495aa;font-size:10px}}.message{{padding-top:6px;color:#d4dce7;font-size:12px;line-height:1.5;overflow-wrap:anywhere}}
.shared{{color:#89c9f1}}.emote{{display:inline-block;max-width:54px;max-height:54px;vertical-align:middle;object-fit:contain}}
</style><div class="chat-list">{body}</div>"""
    generated = payload.get("generated_at")
    generated_text = datetime.fromtimestamp(generated).strftime("%Y-%m-%d %H:%M") if isinstance(generated, int) else "未知"
    return await render_html_to_bytes(_document("世界频道动态", f"活跃频道 {active}/{total} · 生成于 {generated_text}", content))


async def render_banned_card(payload: dict[str, object], *, query: str = "") -> bytes:
    entries = payload.get("entries")
    rows: list[str] = []
    for index, entry in enumerate(entries if isinstance(entries, list) else [], start=1):
        if not isinstance(entry, dict):
            continue
        nickname = _escape(entry.get("nickname") or entry.get("maskedNick") or "未知玩家")
        uid = _escape(entry.get("playerId") or entry.get("maskedId") or "已隐藏")
        segment = _int(entry.get("segment"))
        tier = _escape(tier_label(segment)) if segment else "未知段位"
        score_raw = entry.get("divisionScore")
        score = f"{score_raw:,}" if isinstance(score_raw, int) and not isinstance(score_raw, bool) else "—"
        match_count = _int(entry.get("matchCount"), 1)
        published = _int(entry.get("publishedAt"))
        published_text = datetime.fromtimestamp(published).strftime("%Y-%m-%d") if published else "日期未知"
        announcement = _escape(entry.get("announcementTitle") or "官方公告")
        announcement_url = entry.get("announcementUrl")
        title = (
            f'<a href="{_escape(announcement_url)}">{announcement}</a>'
            if isinstance(announcement_url, str) and announcement_url.startswith("https://")
            else announcement
        )
        rows.append(
            f'<tr><td class="rank">{index:02}</td><td><b>{nickname}</b><small>UID {uid}</small></td>'
            f'<td>{tier}</td><td>{score}</td><td>{match_count}</td><td><small>{published_text}</small><br>{title}</td></tr>'
        )
    table = (
        '<div class="table-wrap"><table><thead><tr><th>#</th><th>玩家</th><th>段位</th>'
        '<th>段位分</th><th>场次</th><th>公告</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
        if rows
        else '<div class="panel empty">没有找到相关封禁记录</div>'
    )
    total = _int(payload.get("total"), len(rows))
    content = f"""<style>
.table-wrap{{overflow:hidden;border:1px solid rgba(165,190,218,.18);border-radius:8px;background:rgba(17,27,41,.8)}}
table{{width:100%;border-collapse:collapse;font-size:11px}}th{{padding:12px 10px;text-align:left;color:#8fa5bd;background:rgba(55,83,111,.25);font-size:10px}}
td{{padding:11px 10px;border-top:1px solid rgba(165,190,218,.12);color:#d9e2ec;vertical-align:top}}td small{{display:inline-block;margin-top:4px;color:#90a1b7;font-size:9px}}
td a{{color:#79c9f5;text-decoration:none}}td.rank{{color:#78c7f4;font:700 12px monospace}}
</style>{table}"""
    subtitle = f"{'检索：' + query + ' · ' if query else ''}匹配记录 {total} 条 · 仅展示公开名单"
    return await render_html_to_bytes(_document("卡拉彼丘封神榜", subtitle, content))


def _dict_items(value: object) -> list[dict[str, object]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


async def render_match_analysis_card(payload: dict[str, object], room_id: str) -> bytes:
    players = _dict_items(payload.get("players"))
    teams = _dict_items(payload.get("teams"))
    rounds = sorted(_dict_items(payload.get("rounds")), key=lambda item: _int(item.get("index")))
    observations = payload.get("observations") if isinstance(payload.get("observations"), dict) else {}
    round_results = _dict_items(observations.get("round_results")) if isinstance(observations, dict) else []
    result_by_round = {
        _int(item.get("round")): item for item in round_results if _int(item.get("round")) > 0
    }
    team_names: dict[str, str] = {}
    player_teams: dict[str, str] = {}
    for index, team in enumerate(teams):
        raw_id = team.get("team_id")
        team_id = str(raw_id) if raw_id is not None else str(index + 1)
        team_names[team_id] = f"队伍 {index + 1}"
        for player_id in team.get("player_ids", []) if isinstance(team.get("player_ids"), list) else []:
            player_teams[str(player_id)] = team_id

    attack = observations.get("attacks") if isinstance(observations, dict) else {}
    combat = attack.get("combat_only") if isinstance(attack, dict) and isinstance(attack.get("combat_only"), dict) else {}
    accuracy_by_player: dict[str, dict[str, object]] = {}
    accuracy_rows = _dict_items(combat.get("players")) if isinstance(combat, dict) else []
    if not accuracy_rows and isinstance(attack, dict):
        accuracy_rows = _dict_items(attack.get("players"))
    for item in accuracy_rows:
        raw_id = item.get("player_id")
        if raw_id is not None:
            accuracy_by_player[str(raw_id)] = item

    player_rows: list[str] = []
    for player in sorted(players, key=lambda item: (-_int(item.get("kills")), _escape(item.get("nickname", "")))):
        player_id = str(player.get("player_id", ""))
        accuracy = accuracy_by_player.get(player_id, {})
        projectile = accuracy.get("observed_projectile_accuracy") if isinstance(accuracy, dict) else None
        headshot = accuracy.get("observed_headshot_rate") if isinstance(accuracy, dict) else None
        projectile_text = f"{_float(projectile) * 100:.1f}%" if isinstance(projectile, (int, float)) else "—"
        headshot_text = f"{_float(headshot) * 100:.1f}%" if isinstance(headshot, (int, float)) else "—"
        team_name = team_names.get(player_teams.get(player_id, ""), "观战/未分队")
        role_id = _int(player.get("role_id"))
        player_rows.append(
            f'<tr><td><b>{_escape(player.get("nickname") or player_id or "未知玩家")}</b>'
            f'<small>{_escape(team_name)} · UID { _escape(player_id) }</small></td>'
            f'<td>{role_id if role_id else "—"}</td><td>{_int(player.get("kills"))}</td>'
            f'<td>{_int(player.get("deaths"))}</td><td>{_int(player.get("assists"))}</td>'
            f'<td>{_int(player.get("damage")):,}</td><td>{_int(player.get("head_hits"))}</td>'
            f'<td>{projectile_text}</td><td>{headshot_text}</td></tr>'
        )

    round_rows: list[str] = []
    for round_item in rounds:
        index = _int(round_item.get("index"))
        result = result_by_round.get(index, {})
        winner_id = result.get("winner_team_id") if isinstance(result, dict) else None
        winner = team_names.get(str(winner_id), "结果未记录") if winner_id is not None else "结果未记录"
        phase = result.get("phase") if isinstance(result, dict) else ""
        phase_names = {
            "first_half": "上半场",
            "second_half": "下半场",
            "first_half_extra": "加时赛",
            "second_half_extra": "加时赛",
        }
        round_players = _dict_items(round_item.get("players"))
        top_players = sorted(round_players, key=lambda item: (-_int(item.get("kills")), -_int(item.get("damage"))))[:4]
        detail = "　".join(
            f"{_escape(item.get('player_id', ''))} {_int(item.get('kills'))}/{_int(item.get('deaths'))}/{_int(item.get('assists'))} · {_int(item.get('damage'))}伤害"
            for item in top_players
        ) or "本回合玩家统计暂缺"
        reason = result.get("end_reason") if isinstance(result, dict) else ""
        round_rows.append(
            f'<article class="round panel"><div class="round-title"><b>第 {index} 回合</b>'
            f'<span>{_escape(phase_names.get(phase, phase or "阶段未知"))} · {_escape(winner)} · {_escape(reason or "结束原因未知")}</span></div>'
            f'<div class="round-detail">{detail}</div></article>'
        )
    player_table = (
        '<div class="table-wrap"><table><thead><tr><th>玩家 / 队伍</th><th>角色 ID</th><th>击杀</th><th>死亡</th>'
        '<th>助攻</th><th>伤害</th><th>爆头</th><th>命中率</th><th>爆头率</th></tr></thead><tbody>'
        + "".join(player_rows)
        + "</tbody></table></div>"
        if player_rows
        else '<div class="panel empty">回放解析没有返回玩家汇总数据</div>'
    )
    rounds_html = "".join(round_rows) if round_rows else '<div class="panel empty">回放解析没有返回分回合数据</div>'
    duration_ms = _int(payload.get("duration_ms"), _int(payload.get("replay_length_ms")))
    duration_text = f"{duration_ms // 60000}:{(duration_ms // 1000) % 60:02d}" if duration_ms > 0 else "未知"
    content = f"""<style>
.summary{{display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin-bottom:14px}}.metric{{padding:12px 14px}}
.metric label{{display:block;color:#93a7bf;font-size:9px}}.metric b{{display:block;margin-top:6px;font-size:18px}}
.section-title{{margin:17px 0 9px;color:#c9d8e8;font-size:13px;font-weight:700}}.table-wrap{{overflow:auto;border:1px solid rgba(165,190,218,.17);border-radius:8px;background:rgba(17,27,41,.8)}}
table{{width:100%;border-collapse:collapse;font-size:10px;white-space:nowrap}}th{{padding:10px 8px;color:#91a6bd;text-align:left;background:rgba(55,83,111,.22)}}
td{{padding:9px 8px;border-top:1px solid rgba(165,190,218,.12);color:#d7e2ee}}td small{{display:block;margin-top:4px;color:#91a2b6;font-size:8px}}
.round-list{{display:grid;gap:7px}}.round{{padding:10px 13px}}.round-title{{display:flex;justify-content:space-between;gap:12px;font-size:11px}}.round-title span{{color:#97bad1}}
.round-detail{{padding-top:7px;color:#aebdd0;font-size:9px;line-height:1.55;overflow-wrap:anywhere}}
</style><div class="summary"><div class="metric panel"><label>总时长</label><b>{duration_text}</b></div>
<div class="metric panel"><label>参战玩家</label><b>{len(players)}</b></div><div class="metric panel"><label>回合数</label><b>{len(rounds)}</b></div>
<div class="metric panel"><label>地图 / 模式</label><b>回放解析</b></div></div>
<div class="section-title">全场玩家统计</div>{player_table}<div class="section-title">逐回合数据</div><div class="round-list">{rounds_html}</div>"""
    title = f"对局分析 · {room_id}"
    return await render_html_to_bytes(_document(title, "基于 Dakanu 回放解析数据 · 角色 ID 保留接口原值", content, width=940))
