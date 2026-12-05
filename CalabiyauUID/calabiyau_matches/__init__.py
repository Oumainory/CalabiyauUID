"""卡拉彼丘历史战绩命令。"""

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.logger import logger
from gsuid_core.models import Event

from .matches_services import resolve_match_player_id, build_recent_matches_card
from ..utils.api.dakanu import DakanuError
from ..utils.helper.refresh import refresh_player_data
from .match_analysis_services import parse_analysis_room_id, build_match_analysis_card
from ..utils.helper.player_data import load_player_snapshot
from ..utils.helper.resolve_player import parse_region_keyword

sv_matches = SV("卡拉彼丘历史战绩")


@sv_matches.on_command("历史战绩", block=True)
async def calabiyau_recent_matches(bot: Bot, ev: Event) -> None:
    player_id, region, error = await resolve_match_player_id(ev)
    if error is not None:
        await bot.send(error)
        return
    await bot.send("正在同步最新战绩，通常需要 10～30 秒，完成后会发图。")
    try:
        snapshot = (await refresh_player_data(player_id, force=True, region=region)).snapshot
    except (DakanuError, RuntimeError) as exc:
        snapshot = await load_player_snapshot(player_id, region=region)
        if snapshot is None:
            await bot.send(str(exc))
            return
        await bot.send(f"最新数据刷新失败：{exc}\n先显示本地快照。")
    try:
        image = await build_recent_matches_card(player_id, snapshot, region=region)
    except DakanuError as exc:
        await bot.send(str(exc))
        return
    except Exception:
        logger.exception("[卡拉彼丘·历史战绩] 渲染卡片失败")
        await bot.send("历史战绩卡片生成失败，请稍后再试。")
        return
    await bot.send(image)


@sv_matches.on_command("对局分析", block=True, timeout=120.0, background=True)
async def calabiyau_match_analysis(bot: Bot, ev: Event) -> None:
    query, region = parse_region_keyword(ev.text.strip())
    arguments = query.split()
    room_id = parse_analysis_room_id(arguments[0]) if len(arguments) == 1 else None
    if room_id is None:
        await bot.send("请在命令后附带正确的对局 ID。\n例如：kq对局分析 123456789012345678")
        return
    await bot.send("正在拉取该场对局的回放统计，通常需要一些时间，请稍候...")
    try:
        image = await build_match_analysis_card(room_id, region=region)
    except DakanuError as exc:
        await bot.send(str(exc))
        return
    except RuntimeError:
        logger.exception(f"[卡拉彼丘·对局分析] 渲染对局 {room_id} 分析卡片失败")
        await bot.send("对局分析卡片生成失败，请稍后再试。")
        return
    await bot.send(image)
