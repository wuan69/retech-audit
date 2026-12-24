from unittest.mock import patch
import pytest
from scripts import launcher


@pytest.mark.parametrize("choice,expected", [
    ("1","real"), ("2","replay"), ("3","--https"), ("4","--wear"),
    ("5","Install"), ("6","Remove"), ("7","backend.ml_train"), ("8","pytest"),
    ("9","backend.setup_gemini"), ("10","Status"), ("11","test_market24.py"),
    ("12","test_storage32.py"), ("13","pip"), ("14","mock")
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
