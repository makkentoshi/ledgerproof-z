from evals import __main__ as evals


def test_evals_pass(capsys):
    assert evals.main(["--random", "120", "--seed", "3"]) == 0, capsys.readouterr().out


def test_evals_fail_when_the_audit_is_broken(monkeypatch, capsys):
    monkeypatch.setattr(evals, "is_clean", lambda *_: True)
    assert evals.main(["--random", "24"]) == 1
    assert "missed" in capsys.readouterr().out
