from datetime import date, datetime

import pytest

from discord_planning.parser import PlanningParseError, parse_message


TODAY = date(2027, 1, 4)


def test_add_appointment_tomorrow():
    command = parse_message(
        "ajoute rendez-vous dentiste demain à 18h",
        today=TODAY,
    )
    assert command is not None
    assert command.action == "add"
    assert command.kind == "appointment"
    assert command.title == "dentiste"
    assert command.local_start == datetime(2027, 1, 5, 18, 0)


def test_add_task_friday_with_minutes():
    command = parse_message(
        "ajoute tâche courses vendredi à 09h30",
        today=TODAY,
    )
    assert command is not None
    assert command.kind == "task"
    assert command.title == "courses"
    assert command.local_start == datetime(2027, 1, 8, 9, 30)


def test_add_iso_date_and_colon_time():
    command = parse_message(
        "ajoute rdv reunion 2027-02-03 à 14:15",
        today=TODAY,
    )
    assert command is not None
    assert command.title == "reunion"
    assert command.local_start == datetime(2027, 2, 3, 14, 15)


def test_add_french_date():
    command = parse_message(
        "ajoute rendez-vous dentiste 05/01/2027 à 18h",
        today=TODAY,
    )
    assert command is not None
    assert command.local_start == datetime(2027, 1, 5, 18, 0)


def test_add_today():
    command = parse_message(
        "ajoute rendez-vous dentiste aujourd'hui à 08h",
        today=TODAY,
    )
    assert command is not None
    assert command.local_start == datetime(2027, 1, 4, 8, 0)


def test_add_next_weekday():
    command = parse_message(
        "ajoute rendez-vous dentiste lundi prochain à 10h",
        today=TODAY,
    )
    assert command is not None
    assert command.local_start == datetime(2027, 1, 11, 10, 0)


def test_add_same_weekday_means_today():
    command = parse_message(
        "ajoute rendez-vous dentiste lundi à 10h",
        today=TODAY,
    )
    assert command is not None
    assert command.local_start == datetime(2027, 1, 4, 10, 0)


def test_add_with_accented_verb_and_short_hour():
    command = parse_message("Crée tâche courses demain à 9h", today=TODAY)
    assert command is not None
    assert command.kind == "task"
    assert command.local_start == datetime(2027, 1, 5, 9, 0)


def test_list_command():
    command = parse_message("montre mon planning", today=TODAY)
    assert command is not None
    assert command.action == "list"


def test_cancel_command():
    command = parse_message("annule 12", today=TODAY)
    assert command is not None
    assert command.action == "cancel"
    assert command.entry_id == 12


def test_done_command():
    command = parse_message("termine 3", today=TODAY)
    assert command is not None
    assert command.action == "done"
    assert command.entry_id == 3


def test_unrelated_message_is_ignored():
    assert parse_message("bonjour", today=TODAY) is None


def test_missing_date_is_rejected():
    with pytest.raises(PlanningParseError):
        parse_message("ajoute rendez-vous dentiste à 18h", today=TODAY)


def test_missing_time_is_rejected():
    with pytest.raises(PlanningParseError):
        parse_message("ajoute rendez-vous dentiste demain", today=TODAY)


def test_missing_title_is_rejected():
    with pytest.raises(PlanningParseError):
        parse_message("ajoute rendez-vous demain à 18h", today=TODAY)


def test_invalid_date_is_rejected():
    with pytest.raises(PlanningParseError):
        parse_message(
            "ajoute rendez-vous dentiste 2027-02-30 à 18h",
            today=TODAY,
        )
