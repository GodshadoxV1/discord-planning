import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    guild_id: int
    channel_id: int
    database_path: str
    timezone_name: str
    reminder_lead_minutes: int

    @classmethod
    def from_env(cls) -> "Config":
        load_dotenv()
        reminder_lead_minutes = _optional_int("REMINDER_LEAD_MINUTES", 15)
        if reminder_lead_minutes <= 0:
            raise ValueError("REMINDER_LEAD_MINUTES doit être supérieur à 0.")
        return cls(
            bot_token=_required("DISCORD_BOT_TOKEN"),
            guild_id=_required_int("DISCORD_GUILD_ID"),
            channel_id=_required_int("DISCORD_CHANNEL_ID"),
            database_path=os.getenv("DATABASE_PATH", "planning.db").strip() or "planning.db",
            timezone_name=os.getenv("TIMEZONE", "Europe/Paris").strip() or "Europe/Paris",
            reminder_lead_minutes=reminder_lead_minutes,
        )


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"{name} est requis.")
    return value


def _required_int(name: str) -> int:
    value = _required(name)
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"{name} doit être un entier.") from None


def _optional_int(name: str, default: int) -> int:
    value = os.getenv(name, "").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"{name} doit être un entier.") from None
