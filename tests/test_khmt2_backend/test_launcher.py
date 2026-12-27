from unittest.mock import patch
import pytest
from scripts import launcher


@pytest.mark.parametrize("choice,expected", [
    ("1","real"), ("2","replay"), ("3","--https"), ("4","--wear"),
    ("5","Install"), ("6","Remove"), ("7","backend.ml_train"), ("8","pytest"),
    ("9","backend.setup_gemini"), ("10","Status"), ("11","test_market24.py"),
    ("12","test_storage32.py"), ("13","pip"), ("14","mock"), ("15","catalog4"), ("16","resale"), ("17","replay")
])
def test_menu(choice,expected,monkeypatch,tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY","offline")
    monkeypatch.setattr(launcher.os, "startfile", lambda path:None, raising=False)
    monkeypatch.setattr(launcher,"ROOT",tmp_path)
    (tmp_path/".venv").mkdir()
    for f in ("requirements-khmt2.txt","requirements-ml.txt"):
        (tmp_path/f).touch()
    with patch("builtins.input",side_effect=["2","192.168.1.142"]), patch.object(launcher,"run") as run:
        launcher.dispatch(choice)
        assert expected in str(run.call_args_list)
        if choice in ("2","3"):
            assert run.call_args.kwargs["LIVE_REPLAY"]=="1"
            assert "--market" in run.call_args.args
        if choice=="3":
            assert "192.168.1.142" in run.call_args.args
        if choice=="14":
            assert "--market" not in run.call_args.args


def test_missing_key_stops_on_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY","")
    with patch.object(launcher,"module",side_effect=RuntimeError) as call:
        with pytest.raises(RuntimeError):
            launcher.serve("real")
        call.assert_called_once_with("backend.setup_gemini")


@pytest.mark.parametrize("path,action", [
    ("1", "1"), ("2", "3"), ("31", "17"), ("32", "2"), ("33", "14"),
    ("4", "9"), ("511", "8"), ("512", "11"), ("513", "12"), ("52", "4"),
    ("531", "10"), ("532", "5"), ("533", "6"), ("54", "15"), ("55", "7"),
    ("56", "16"), ("57", "13"),
])
def test_launcher_routes(path, action):
    with patch("builtins.input", side_effect=list(path + "0" * len(path))), \
            patch.object(launcher, "dispatch") as dispatch:
        launcher.main()
        dispatch.assert_called_once_with(action)


def test_back_and_invalid_choice(capsys):
    with patch("builtins.input", side_effect=["8", "5", "3", "4", "0", "0", "3", "1", "0", "0"]), \
            patch.object(launcher, "dispatch") as dispatch:
        launcher.main()
        dispatch.assert_called_once_with("17")
    output = capsys.readouterr().out
    assert "0 đến 5" in output and "0 đến 3" in output


def test_menu_recovers_after_error():
    with patch("builtins.input", side_effect=list("5112000")), \
            patch.object(launcher, "dispatch", side_effect=[OSError("offline"), None]) as dispatch:
        launcher.main()
        assert [c.args for c in dispatch.call_args_list] == [("8",), ("11",)]
