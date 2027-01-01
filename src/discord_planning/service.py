from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from .storage import Entry, PlanningContext, PlanningStore


class PlanningError(Exception):
    pass


class PlanningService:
    def __init__(self, store: PlanningStore, timezone_name: str = "Europe/Paris"):
        self.store = store
        self.timezone_name = timezone_name
        self.timezone = ZoneInfo(timezone_name)

    def add(
        self,
        context: PlanningContext,
        kind: str,
        title: str,
        local_start: datetime,
    ) -> Entry:
        if kind not in {"appointment", "task"}:
            raise PlanningError("Le type doit être « rendez-vous » ou « tâche ».")
        title = title.strip()
        if not title:
            raise PlanningError("Le titre ne peut pas être vide.")
        if local_start.tzinfo is not None:
            raise PlanningError("La date locale ne doit pas contenir de fuseau.")
        starts_at = self._to_utc(local_start)
        return self.store.add_entry(context, kind, title, starts_at, self.timezone_name)

    def _to_utc(self, local_start: datetime) -> datetime:
        candidates = {
            local_start.replace(tzinfo=self.timezone, fold=fold).astimezone(UTC)
            for fold in (0, 1)
        }
        if len(candidates) != 1:
            raise PlanningError(
                "Cette heure est inexistante ou ambiguë à cause du changement d’heure."
            )
        return candidates.pop()

    def list_entries(self, context: PlanningContext) -> list[Entry]:
        return self.store.list_entries(context)

    def done(self, context: PlanningContext, entry_id: int) -> Entry:
        entry = self.store.set_status(context, entry_id, "done")
        if entry is None:
            raise PlanningError("Élément introuvable ou déjà terminé/annulé.")
        return entry

    def cancel(self, context: PlanningContext, entry_id: int) -> Entry:
        entry = self.store.set_status(context, entry_id, "cancelled")
        if entry is None:
            raise PlanningError("Élément introuvable ou déjà terminé/annulé.")
        return entry

    def due_reminders(
        self,
        context: PlanningContext,
        now: datetime,
        lead_minutes: int,
    ) -> list[Entry]:
        return self.store.due_for_reminder(context, now, lead_minutes)

    def mark_reminded(
        self,
        context: PlanningContext,
        entry_id: int,
        sent_at: datetime,
    ) -> None:
        self.store.mark_reminder_sent(context, entry_id, sent_at)
