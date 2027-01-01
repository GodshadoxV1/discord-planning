from datetime import UTC, datetime, timedelta

from discord_planning.storage import PlanningContext


def test_add_and_get_entry(store, context):
    starts_at = datetime(2027, 1, 5, 17, 0, tzinfo=UTC)
    entry = store.add_entry(context, "task", "courses", starts_at, "Europe/Paris")
    loaded = store.get_entry(context, entry.id)
    assert loaded is not None
    assert loaded.title == "courses"
    assert loaded.starts_at == starts_at
    assert loaded.status == "scheduled"


def test_entries_are_isolated_by_channel(store, context):
    entry = store.add_entry(
        context,
        "task",
        "courses",
        datetime(2027, 1, 5, 17, 0, tzinfo=UTC),
        "Europe/Paris",
    )
    other = PlanningContext(guild_id=9, channel_id=9)
    assert store.list_entries(other) == []
    assert store.get_entry(other, entry.id) is None


def test_due_reminders_respect_lead_time(store, context):
    now = datetime(2027, 1, 5, 12, 0, tzinfo=UTC)
    soon = store.add_entry(
        context,
        "task",
        "soon",
        now + timedelta(minutes=10),
        "Europe/Paris",
    )
    store.add_entry(
        context,
        "task",
        "later",
        now + timedelta(minutes=20),
        "Europe/Paris",
    )
    due = store.due_for_reminder(context, now, 15)
    assert [entry.id for entry in due] == [soon.id]


def test_past_entries_do_not_remind(store, context):
    now = datetime(2027, 1, 5, 12, 0, tzinfo=UTC)
    store.add_entry(
        context,
        "task",
        "past",
        now - timedelta(minutes=1),
        "Europe/Paris",
    )
    assert store.due_for_reminder(context, now, 15) == []


def test_reminder_is_marked_once(store, context):
    now = datetime(2027, 1, 5, 12, 0, tzinfo=UTC)
    entry = store.add_entry(
        context,
        "task",
        "soon",
        now + timedelta(minutes=10),
        "Europe/Paris",
    )
    store.mark_reminder_sent(context, entry.id, now)
    assert store.due_for_reminder(context, now, 15) == []
    loaded = store.get_entry(context, entry.id)
    assert loaded is not None
    assert loaded.reminder_sent_at == now


def test_status_cannot_be_changed_twice(store, context):
    entry = store.add_entry(
        context,
        "task",
        "test",
        datetime(2027, 1, 5, 17, 0, tzinfo=UTC),
        "Europe/Paris",
    )
    assert store.set_status(context, entry.id, "cancelled") is not None
    assert store.set_status(context, entry.id, "done") is None
