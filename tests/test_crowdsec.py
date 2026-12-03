import time

from juanitor import state
from juanitor.checks import security


def setup_db(tmp_path, monkeypatch, old_total):
    monkeypatch.setattr(state, "DB_PATH", tmp_path / "test.db")
    db = state.connect()
    ninety_minutes_ago = int(time.time()) - 90 * 60
    db.execute("INSERT INTO readings VALUES (?, ?, ?)",
               (ninety_minutes_ago, "security:crowdsec", old_total))
    return db


def test_counter_going_down_is_not_an_attack(tmp_path, monkeypatch):
    db = setup_db(tmp_path, monkeypatch, old_total=49)
    monkeypatch.setattr(security, "crowdsec_metrics",
                        lambda: ({"crowdsecurity/http-probing": 44.0}, 0))
    assert security.check_crowdsec(db)["level"] == "ok"


def test_real_burst_is_still_caught(tmp_path, monkeypatch):
    db = setup_db(tmp_path, monkeypatch, old_total=49)
    monkeypatch.setattr(security, "crowdsec_metrics",
                        lambda: ({"crowdsecurity/http-probing": 70.0}, 3))
    result = security.check_crowdsec(db)
    assert result["level"] == "warning"
    assert "21 attacks" in result["title"]
