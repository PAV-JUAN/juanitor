import time

import pytest

from juanitor import state


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(state, "DB_PATH", tmp_path / "test.db")
    connection = state.connect()
    yield connection
    connection.close()


def finding(level, key="disk:/"):
    return {"key": key, "check": "disk", "level": level,
            "title": "test", "details": "test", "value": 50}


def test_first_problem_alerts(db):
    assert state.decide(db, finding("warning")) == "alert"


def test_same_problem_stays_quiet(db):
    state.decide(db, finding("warning"))
    assert state.decide(db, finding("warning")) is None


def test_problem_getting_worse_alerts_again(db):
    state.decide(db, finding("warning"))
    assert state.decide(db, finding("urgent")) == "alert"


def test_fixed_problem_is_resolved(db):
    state.decide(db, finding("warning"))
    assert state.decide(db, finding("ok")) == "resolved"


def test_healthy_from_the_start_says_nothing(db):
    assert state.decide(db, finding("ok")) is None


def test_reminder_after_24_hours(db, monkeypatch):
    state.decide(db, finding("warning"))
    later = time.time() + 25 * 3600
    monkeypatch.setattr(state.time, "time", lambda: later)
    assert state.decide(db, finding("warning")) == "alert"


def test_removed_containers_are_forgotten(db):
    state.decide(db, finding("urgent", key="container:crashtest"))
    gone = state.forget_missing(db, "container:", seen_keys=set())
    assert gone == ["container:crashtest"]
