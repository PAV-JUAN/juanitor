from pathlib import Path

from juanitor.checks import backup, containers, security, smart


# ---------- Backup log ----------

def test_backup_reads_latest_status(tmp_path, monkeypatch):
    log = tmp_path / "backup.log"
    log.write_text(
        "BACKUP_STATUS=OK\n"
        "BACKUP_STATUS=OK 1000\n"
        "RESTORE TEST FAILED: something\n"
        "RESTORE_TEST=FAILED 1010\n"
        "BACKUP_STATUS=FAILED 2000 line 68\n"
    )
    monkeypatch.setattr(backup, "LOG", log)
    statuses = backup.latest_statuses()
    assert statuses["BACKUP_STATUS"] == ("FAILED", 2000)
    assert statuses["RESTORE_TEST"] == ("FAILED", 1010)


def test_backup_still_found_after_log_rotation(tmp_path, monkeypatch):
    log = tmp_path / "backup.log"
    (tmp_path / "backup.log.1").write_text("BACKUP_STATUS=OK 1500\n")
    log.write_text("")
    monkeypatch.setattr(backup, "LOG", log)
    assert backup.latest_statuses()["BACKUP_STATUS"] == ("OK", 1500)


# ---------- SSH log ----------

SSH_LOG = (
    "Nov 03 02:14:09 juanito sshd-session[91]: Accepted publickey for juan from 192.168.0.200 port 51234 ssh2\n"
    "Nov 03 02:15:00 juanito sshd-session[92]: Invalid user admin from 192.168.0.55 port 4022\n"
    "Nov 03 02:15:05 juanito sshd-session[92]: Failed password for invalid user admin from 192.168.0.55 port 4022 ssh2\n"
    "Nov 03 02:20:00 juanito sshd-session[93]: Accepted publickey for juan from 8.8.8.8 port 51000 ssh2\n"
)


def test_ssh_failed_login_lines_are_counted():
    failures = [line for line in SSH_LOG.splitlines()
                if security.FAILED.search(line)]
    assert len(failures) == 2


def test_ssh_logins_are_extracted():
    assert security.ACCEPTED.findall(SSH_LOG) == [
        ("juan", "192.168.0.200"), ("juan", "8.8.8.8")]


def test_trusted_addresses():
    assert security.trusted("192.168.0.200")
    assert security.trusted("100.101.102.103")
    assert security.trusted("127.0.0.1")
    assert not security.trusted("8.8.8.8")
    assert not security.trusted("not-an-ip")


# ---------- SMART ----------

def drive(raw=None, passed=True, temp=34):
    table = [{"id": i, "raw": {"value": v}} for i, v in (raw or {}).items()]
    return {"model_name": "Test SSD", "smart_status": {"passed": passed},
            "ata_smart_attributes": {"table": table},
            "temperature": {"current": temp}, "power_on_time": {"hours": 100}}


def test_healthy_drive_is_ok():
    assert smart.check_drive(Path("sda.json"), drive({5: 0}))["level"] == "ok"


def test_a_few_bad_sectors_is_a_warning():
    result = smart.check_drive(Path("sda.json"), drive({5: 3}))
    assert result["level"] == "warning"
    assert "3 reallocated sectors" in result["title"]


def test_many_bad_sectors_is_urgent():
    assert smart.check_drive(Path("sda.json"), drive({5: 8, 197: 4}))["level"] == "urgent"


def test_failed_health_is_urgent():
    assert smart.check_drive(Path("sda.json"), drive(passed=False))["level"] == "urgent"


def test_hot_drive():
    assert smart.check_drive(Path("sda.json"), drive(temp=65))["level"] == "warning"
    assert smart.check_drive(Path("sda.json"), drive(temp=72))["level"] == "urgent"


# ---------- Docker logs ----------

class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass


def packet(stream, text):
    data = text.encode()
    return bytes([stream, 0, 0, 0]) + len(data).to_bytes(4, "big") + data


def test_docker_log_packets_are_decoded(monkeypatch):
    raw = packet(1, "starting app\n") + packet(2, "FATAL: config missing\n")
    monkeypatch.setattr(containers.requests, "get",
                        lambda *args, **kwargs: FakeResponse(raw))
    assert containers.container_logs("demo") == "starting app\nFATAL: config missing\n"


def test_plain_text_logs_are_kept(monkeypatch):
    monkeypatch.setattr(containers.requests, "get",
                        lambda *args, **kwargs: FakeResponse(b"hello\n"))
    assert containers.container_logs("demo") == "hello\n"
