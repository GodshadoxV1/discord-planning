import pytest

from discord_planning.storage import PlanningContext, PlanningStore


@pytest.fixture
def store(tmp_path):
    return PlanningStore(tmp_path / "planning-test.db")


@pytest.fixture
def context():
    return PlanningContext(guild_id=1, channel_id=2)
