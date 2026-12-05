"""卡拉彼丘当前可用兑换码命令。"""

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.logger import logger
from gsuid_core.models import Event

from ..utils.api.biligame_wiki import WikiError, fetch_active_redeem_codes
from ..utils.helper.cdkey_remind import format_redeem_codes_text

sv_cdkey = SV("卡拉彼丘兑换码")


@sv_cdkey.on_fullmatch("兑换码", block=True)
async def calabiyau_redeem_codes(bot: Bot, ev: Event) -> None:
    try:
        items = await fetch_active_redeem_codes()
    except WikiError as exc:
        logger.warning(f"[卡拉彼丘·兑换码] 获取兑换码失败：{exc}")
        await bot.send(str(exc))
        return
    await bot.send(format_redeem_codes_text(items))
