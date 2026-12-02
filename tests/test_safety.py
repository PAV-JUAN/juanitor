from juanitor.ai import find_issues, is_safe


def test_read_only_commands_are_allowed():
    assert is_safe("ls -la /mnt/backup")
    assert is_safe("df -h")
    assert is_safe("docker logs jellyfin")
    assert is_safe("sudo du -sh /var")


def test_changing_commands_are_hidden():
    assert not is_safe("rm -rf /mnt/backup")
    assert not is_safe("restic restore latest --target /mnt/backup")
    assert not is_safe("sudo iptables -A INPUT -j DROP")
    assert not is_safe("killall -9 ffmpeg")
    assert not is_safe("docker restart jellyfin")
    assert not is_safe("smartctl -t long /dev/sda")


def test_prefix_tricks_are_not_allowed():
    assert not is_safe("lsblkfake")
    assert not is_safe("dfx -h")


def answer(summary="", cause="", fix="", confidence="medium"):
    return {"summary": summary, "cause": cause, "fix": fix,
            "confidence": confidence}


def test_growth_claim_without_history_is_caught():
    evidence = "History: unknown, there is no past data."
    issues = find_issues(answer(cause="The folder has grown a lot."), evidence)
    assert [kind for kind, _ in issues] == ["history"]


def test_growth_claim_with_history_is_fine():
    evidence = "History: 70% full 48 hours ago, 93% now."
    assert find_issues(answer(cause="The folder has grown a lot."), evidence) == []


def test_unmounted_drive_must_be_mentioned():
    evidence = "Mount check: the backup drive is NOT mounted at /mnt/backup right now."
    forgot = find_issues(answer(cause="The config file is missing."), evidence)
    assert [kind for kind, _ in forgot] == ["mount"]
    mentioned = find_issues(answer(cause="The drive is not mounted."), evidence)
    assert mentioned == []
