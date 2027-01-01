import asyncio
from datetime import datetime

from discord_planning.bot import PlanningBot
from discord_planning.config import Config
from discord_planning.parser import ParsedCommand
from discord_planning.service import PlanningService


def _config(tmp_path):
    return Config(
        bot_token="test-token",
        guild_id=1,
        channel_id=2,
        database_path=str(tmp_path / "bot.db"),
        timezone_name="Europe/Paris",
        reminder_lead_minutes=15,
    )


def test_planning_command_is_registered(store, tmp_path):
    async def scenario():
        bot = PlanningBot(_config(tmp_path), PlanningService(store, "Europe/Paris"))
        await bot.setup_hook()
        assert bot.tree.get_command("planning") is not None
        await bot.close()

    asyncio.run(scenario())


def test_execute_add_and_list(store, context, tmp_path):
    async def scenario():
        bot = PlanningBot(_config(tmp_path), PlanningService(store, "Europe/Paris"))
        command = ParsedCommand(
            action="add",
            kind="appointment",
            title="dentiste",
            local_start=datetime(2027, 1, 5, 18, 0),
        )
        added = bot._execute(command, context)
        listed = bot._execute(ParsedCommand(action="list"), context)
        assert "dentiste" in added
        assert "dentiste" in listed
        await bot.close()

    asyncio.run(scenario())


def test_private_channel_authorization(store, tmp_path):
    async def scenario():
        bot = PlanningBot(_config(tmp_path), PlanningService(store, "Europe/Paris"))
        assert bot._authorized(1, 2)
        assert not bot._authorized(1, 3)
        assert not bot._authorized(9, 2)
        await bot.close()

    asyncio.run(scenario())
