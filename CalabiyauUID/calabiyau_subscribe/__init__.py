"""卡拉彼丘兑换码与活动结束提醒订阅。"""

from datetime import timedelta

from gsuid_core.sv import SV
from gsuid_core.aps import scheduler
from gsuid_core.bot import Bot
from gsuid_core.models import Event
from gsuid_core.server import on_core_start

from ..utils.api.biligame_wiki import beijing_now
from ..utils.helper.cdkey_remind import (
    sync_cdkey_reminders,
    subscribe_cdkey_reminder,
    unsubscribe_cdkey_reminder,
)
from ..utils.helper.activity_remind import (
    sync_activity_reminders,
    subscribe_activity_reminder,
    unsubscribe_activity_reminder,
)

sv_activity_subscribe = SV("卡拉彼丘活动订阅")
sv_cdkey_subscribe = SV("卡拉彼丘兑换码订阅")
_STARTUP_DELAY = timedelta(seconds=30)


@sv_activity_subscribe.on_fullmatch("订阅活动结束提醒", block=True)
async def calabiyau_subscribe_activity(bot: Bot, ev: Event) -> None:
    await bot.send(await subscribe_activity_reminder(ev))


@sv_activity_subscribe.on_fullmatch("取消订阅活动结束提醒", block=True)
async def calabiyau_unsubscribe_activity(bot: Bot, ev: Event) -> None:
    await bot.send(await unsubscribe_activity_reminder(ev))


@sv_cdkey_subscribe.on_fullmatch("订阅兑换码", block=True)
async def calabiyau_subscribe_cdkey(bot: Bot, ev: Event) -> None:
    await bot.send(await subscribe_cdkey_reminder(ev))


@sv_cdkey_subscribe.on_fullmatch("取消订阅兑换码", block=True)
async def calabiyau_unsubscribe_cdkey(bot: Bot, ev: Event) -> None:
    await bot.send(await unsubscribe_cdkey_reminder(ev))


@scheduler.scheduled_job("interval", hours=2, id="klbq_activity_remind_sync", replace_existing=True)
async def scheduled_activity_remind_sync() -> None:
    await sync_activity_reminders()


@on_core_start
async def on_start_activity_remind_sync() -> None:
    scheduler.add_job(
        sync_activity_reminders,
        "date",
        run_date=beijing_now() + _STARTUP_DELAY,
        id="klbq_activity_remind_startup",
        replace_existing=True,
    )


@scheduler.scheduled_job("interval", hours=2, id="klbq_cdkey_remind_sync", replace_existing=True)
async def scheduled_cdkey_remind_sync() -> None:
    await sync_cdkey_reminders()


@on_core_start
async def on_start_cdkey_remind_sync() -> None:
    scheduler.add_job(
        sync_cdkey_reminders,
        "date",
        run_date=beijing_now() + _STARTUP_DELAY,
        id="klbq_cdkey_remind_startup",
        replace_existing=True,
    )
