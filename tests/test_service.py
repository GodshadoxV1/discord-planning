from datetime import UTC, datetime

import pytest

from discord_planning.service import PlanningError, PlanningService


@pytest.fixture
def service(store):
    return PlanningService(store, "Europe/Paris")


def test_add_converts_winter_time(service, context):
    entry = service.add(
        context,
        "appointment",
        "dentiste",
        datetime(2027, 1, 5, 18, 0),
    )
    assert entry.starts_at == datetime(2027, 1, 5, 17, 0, tzinfo=UTC)


def test_add_converts_summer_time(service, context):
    entry = service.add(
        context,
        "task",
        "courses",
        datetime(2027, 7, 5, 18, 0),
    )
    assert entry.starts_at == datetime(2027, 7, 5, 16, 0, tzinfo=UTC)


def test_invalid_kind_is_rejected(service, context):
    with pytest.raises(PlanningError):
        service.add(context, "other", "test", datetime(2027, 1, 5, 18, 0))


def test_empty_title_is_rejected(service, context):
    with pytest.raises(PlanningError):
        service.add(context, "task", "  ", datetime(2027, 1, 5, 18, 0))


def test_aware_local_datetime_is_rejected(service, context):
    with pytest.raises(PlanningError):
        service.add(
            context,
            "task",
            "test",
            datetime(2027, 1, 5, 18, 0, tzinfo=UTC),
        )


def test_nonexistent_dst_time_is_rejected(service, context):
    with pytest.raises(PlanningError):
        service.add(context, "task", "test", datetime(2027, 3, 28, 2, 30))


def test_ambiguous_dst_time_is_rejected(service, context):
    with pytest.raises(PlanningError):
        service.add(context, "task", "test", datetime(2027, 10, 31, 2, 30))


def test_list_is_sorted(service, context):
    service.add(context, "task", "plus tard", datetime(2027, 1, 6, 18, 0))
    service.add(context, "task", "plus tôt", datetime(2027, 1, 5, 18, 0))
    assert [entry.title for entry in service.list_entries(context)] == [
        "plus tôt",
        "plus tard",
    ]


def test_done_marks_entry(service, context):
    entry = service.add(context, "task", "test", datetime(2027, 1, 5, 18, 0))
    done = service.done(context, entry.id)
    assert done.status == "done"


def test_cancel_marks_entry_and_hides_it(service, context):
    entry = service.add(context, "task", "test", datetime(2027, 1, 5, 18, 0))
    cancelled = service.cancel(context, entry.id)
    assert cancelled.status == "cancelled"
    assert service.list_entries(context) == []


def test_done_unknown_entry_is_rejected(service, context):
    with pytest.raises(PlanningError):
        service.done(context, 999)
