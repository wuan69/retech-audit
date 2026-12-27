from unittest.mock import patch
import pytest
from backend import setup_gemini as setup


def test_masked_setup(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(setup,"__file__",str(tmp_path/"backend/setup_gemini.py"))
    monkeypatch.setattr(setup.sys.stdin,"isatty",lambda:True,raising=False)
    monkeypatch.setattr(setup,"getpass",lambda *args:"offline-test-value-not-a-real-key")
    env=tmp_path/".env"
    env.write_text("OTHER=yes\n")
    with patch("google.genai.Client") as client:
        get=client.return_value.__enter__.return_value.models.get
        get.side_effect=RuntimeError("offline-test-value-not-a-real-key")
        with pytest.raises(SystemExit) as error:
            setup.main()
        assert env.read_text()=="OTHER=yes\n" and "offline-test-value" not in str(error.value)
        get.side_effect=None
        setup.main()
    assert "OTHER=yes" in env.read_text() and "GEMINI_API_KEY=" in env.read_text()
    assert "offline-test-value" not in str(capsys.readouterr())


@pytest.mark.parametrize("value", ["AQ." + "x"*310, "AIza" + "y"*35])
def test_key_formats(tmp_path,monkeypatch,capsys,value):
    from dotenv import dotenv_values
    monkeypatch.setattr(setup,"__file__",str(tmp_path/"backend/setup_gemini.py"))
    monkeypatch.setattr(setup.sys.stdin,"isatty",lambda:True,raising=False)
    with patch.object(setup,"getpass",side_effect=["", "GEMINI_API_KEY=bad", value]), \
            patch("google.genai.Client") as client:
        setup.main()
        assert client.call_args.kwargs["api_key"] == value
        client.return_value.__enter__.return_value.models.get.assert_called_once()
    assert dotenv_values(tmp_path/".env")["GEMINI_API_KEY"] == value
    assert value not in str(capsys.readouterr())
