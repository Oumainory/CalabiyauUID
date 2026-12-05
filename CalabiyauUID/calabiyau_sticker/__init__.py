"""卡拉彼丘随机表情命令。"""

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.models import Event

from .sticker_services import get_random_sticker, parse_sticker_query

sv_sticker = SV("卡拉彼丘表情包")


@sv_sticker.on_command(("抽表情", "表情包"), block=True)
async def calabiyau_random_sticker(bot: Bot, ev: Event) -> None:
    query, error = parse_sticker_query(ev.text)
    if error is not None:
        await bot.send(error)
        return
    result, error = await get_random_sticker(query)
    if error is not None or result is None:
        await bot.send(error or "获取表情包失败，请稍后再试。")
        return
    await bot.send(result)
