import asyncio
import logging
from datetime import UTC, datetime

import discord
from discord import app_commands
from discord.ext import commands

from .config import Config
from .parser import ParsedCommand, PlanningParseError, parse_message
from .service import PlanningError, PlanningService
from .storage import Entry, PlanningContext, PlanningStore


class PlanningBot(commands.Bot):
    def __init__(self, config: Config, service: PlanningService):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self.config = config
        self.service = service
        self.reminder_task: asyncio.Task | None = None
        self.logger = logging.getLogger(__name__)

    @property
    def context(self) -> PlanningContext:
        return PlanningContext(
            guild_id=self.config.guild_id,
            channel_id=self.config.channel_id,
        )

    async def setup_hook(self) -> None:
        group = app_commands.Group(
            name="planning",
            description="Gère le planning du salon",
        )

        @group.command(name="add", description="Ajoute un rendez-vous ou une tâche")
        @app_commands.describe(
            title="Titre de l’élément",
            date="Date au format YYYY-MM-DD",
            time="Heure au format HH:MM",
        )
        @app_commands.choices(
            kind=[
                app_commands.Choice(name="Rendez-vous", value="appointment"),
                app_commands.Choice(name="Tâche", value="task"),
            ]
        )
        async def add(
            interaction: discord.Interaction,
            title: str,
            date: str,
            time: str,
            kind: app_commands.Choice[str],
        ) -> None:
            await self._slash_add(interaction, title, date, time, kind.value)

        @group.command(name="list", description="Liste le planning")
        async def list_items(interaction: discord.Interaction) -> None:
            await self._slash_list(interaction)

        @group.command(name="done", description="Marque un élément comme terminé")
        @app_commands.describe(entry_id="Numéro affiché par /planning list")
        async def done(interaction: discord.Interaction, entry_id: int) -> None:
            await self._slash_status(interaction, entry_id, "done")

        @group.command(name="cancel", description="Annule un élément")
        @app_commands.describe(entry_id="Numéro affiché par /planning list")
        async def cancel(interaction: discord.Interaction, entry_id: int) -> None:
            await self._slash_status(interaction, entry_id, "cancel")

        self.tree.add_command(group)

    async def on_ready(self) -> None:
        if self.reminder_task is None or self.reminder_task.done():
            self.reminder_task = asyncio.create_task(self.reminder_loop())

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        if not self._authorized(message.guild.id, message.channel.id):
            return
        if message.content.startswith("/"):
            return
        today = datetime.now(self.service.timezone).date()
        try:
            command = parse_message(message.content, today=today)
        except PlanningParseError as error:
            await message.channel.send(str(error))
            return
        if command is None:
            return
        context = PlanningContext(
            guild_id=message.guild.id,
            channel_id=message.channel.id,
        )
        try:
            content = self._execute(command, context)
        except PlanningError as error:
            await message.channel.send(str(error))
            return
        await message.channel.send(content)

    async def _slash_add(
        self,
        interaction: discord.Interaction,
        title: str,
        date_text: str,
        time_text: str,
        kind: str,
    ) -> None:
        context = self._interaction_context(interaction)
        if context is None:
            await self._respond(interaction, "Accès refusé.")
            return
        try:
            date_value = datetime.strptime(date_text, "%Y-%m-%d").date()
            time_value = datetime.strptime(time_text, "%H:%M").time()
        except ValueError:
            await self._respond(
                interaction,
                "Utilise une date YYYY-MM-DD et une heure HH:MM.",
            )
            return
        command = ParsedCommand(
            action="add",
            kind=kind,
            title=title,
            local_start=datetime.combine(date_value, time_value),
        )
        try:
            content = self._execute(command, context)
        except PlanningError as error:
            await self._respond(interaction, str(error))
            return
        await self._respond(interaction, content)

    async def _slash_list(self, interaction: discord.Interaction) -> None:
        context = self._interaction_context(interaction)
        if context is None:
            await self._respond(interaction, "Accès refusé.")
            return
        try:
            content = self._execute(ParsedCommand(action="list"), context)
        except PlanningError as error:
            await self._respond(interaction, str(error))
            return
        await self._respond(interaction, content)

    async def _slash_status(
        self,
        interaction: discord.Interaction,
        entry_id: int,
        action: str,
    ) -> None:
        context = self._interaction_context(interaction)
        if context is None:
            await self._respond(interaction, "Accès refusé.")
            return
        command = ParsedCommand(action=action, entry_id=entry_id)
        try:
            content = self._execute(command, context)
        except PlanningError as error:
            await self._respond(interaction, str(error))
            return
        await self._respond(interaction, content)

    def _interaction_context(
        self,
        interaction: discord.Interaction,
    ) -> PlanningContext | None:
        if interaction.guild is None or interaction.channel is None:
            return None
        if not self._authorized(interaction.guild.id, interaction.channel.id):
            return None
        return self.context

    def _authorized(self, guild_id: int, channel_id: int) -> bool:
        return guild_id == self.config.guild_id and channel_id == self.config.channel_id

    async def _respond(self, interaction: discord.Interaction, content: str) -> None:
        if interaction.response.is_done():
            await interaction.followup.send(content, ephemeral=True)
        else:
            await interaction.response.send_message(content, ephemeral=True)

    def _execute(self, command: ParsedCommand, context: PlanningContext) -> str:
        if command.action == "add":
            if command.kind is None or command.title is None or command.local_start is None:
                raise PlanningError("Commande d’ajout incomplète.")
            entry = self.service.add(
                context,
                command.kind,
                command.title,
                command.local_start,
            )
            timestamp = int(entry.starts_at.timestamp())
            return (
                f"✅ {self._kind_label(entry.kind)} « {entry.title} » ajouté "
                f"pour <t:{timestamp}:F>."
            )
        if command.action == "list":
            entries = self.service.list_entries(context)
            if not entries:
                return "Aucun élément dans le planning."
            lines = [self._format_entry(entry) for entry in entries[:20]]
            if len(entries) > 20:
                lines.append(f"… et {len(entries) - 20} autre(s) élément(s).")
            return "## Planning\n" + "\n".join(lines)
        if command.action in {"done", "cancel"}:
            if command.entry_id is None:
                raise PlanningError("Numéro d’élément manquant.")
            if command.action == "done":
                entry = self.service.done(context, command.entry_id)
                return f"✅ Élément **{entry.id}** terminé."
            entry = self.service.cancel(context, command.entry_id)
            return f"✅ Élément **{entry.id}** annulé."
        raise PlanningError("Commande non reconnue.")

    def _format_entry(self, entry: Entry) -> str:
        timestamp = int(entry.starts_at.timestamp())
        status = "terminé" if entry.status == "done" else "à venir"
        return (
            f"**{entry.id}** — {self._kind_label(entry.kind)} — {entry.title} — "
            f"<t:{timestamp}:F> — {status}"
        )

    @staticmethod
    def _kind_label(kind: str) -> str:
        return "Rendez-vous" if kind == "appointment" else "Tâche"

    async def send_due_reminders(self) -> None:
        entries = self.service.due_reminders(
            self.context,
            datetime.now(UTC),
            self.config.reminder_lead_minutes,
        )
        if not entries:
            return
        channel = self.get_channel(self.config.channel_id)
        if channel is None:
            channel = await self.fetch_channel(self.config.channel_id)
        for entry in entries:
            timestamp = int(entry.starts_at.timestamp())
            await channel.send(
                f"⏰ Rappel : **{entry.title}** — <t:{timestamp}:R>"
            )
            self.service.mark_reminded(
                self.context,
                entry.id,
                datetime.now(UTC),
            )

    async def reminder_loop(self) -> None:
        while True:
            try:
                await self.send_due_reminders()
            except Exception:
                self.logger.exception("Échec du traitement des rappels.")
            await asyncio.sleep(30)

    async def close(self) -> None:
        if self.reminder_task is not None:
            self.reminder_task.cancel()
        await super().close()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    config = Config.from_env()
    store = PlanningStore(config.database_path)
    service = PlanningService(store, config.timezone_name)
    bot = PlanningBot(config, service)
    bot.run(config.bot_token)
