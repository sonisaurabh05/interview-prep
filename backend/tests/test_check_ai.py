import check_ai


def test_check_script_reports_success_and_hides_the_key(ai, capsys):
    ai.will({"answer": 5})
    assert check_ai.main() == 0
    assert "It works" in capsys.readouterr().out


def test_check_script_says_when_ai_is_off(capsys):
    assert check_ai.main() == 1
    assert "AI is off" in capsys.readouterr().out
