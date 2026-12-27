import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from backend.main import app
from tests.contracts import MOCK_CLIENT_INPUT, MOCK_AI_BATTERY_RESULT, MOCK_AI_EXTERIOR_RESULT
from tests.test_khmt2_backend.run_replay import run, files


@pytest.fixture
def send(monkeypatch):
    monkeypatch.setenv("AUDIT_MODE", "replay")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with TestClient(app) as c:
        def post(images=None, data=MOCK_CLIENT_INPUT):
            import os
            if os.getenv("AUDIT_MODE")=="real":
                with patch("backend.services.device_session.read_identity",return_value={"device_model":"iPhone 13","storage_gb":128}):
                    session=c.post("/api/v1/device-session",files={"info":files()["battery"]})
            else:
                session=c.post("/api/v1/device-session")
            c.headers["X-Device-Session"]=session.json()["session_id"]
            return c.post("/api/v1/audit/images", data={"client_input": json.dumps(data)},
                          files=files() if images is None else images)
        yield post


def test_replay_and_qr():
    with patch("backend.ai_engine.vision_auditor._get_client", side_effect=AssertionError):
        run()


def test_missing(send):
    images = files()
    del images["left"]
    assert send(images).status_code == 422


def test_swap(send):
    images = files()
    images["back"] = images["front"]
    assert send(images).status_code == 422


def test_bad_photo(send):
    assert send({**files(), "battery": ("battery.jpg", b"broken")}).status_code == 422


def test_large(send):
    with patch("backend.services.image_audit.LIMIT", 50):
        assert send().status_code == 413


def test_strict(send):
    assert send(data={**MOCK_CLIENT_INPUT, "screen_touch_ok": "false"}).status_code == 422


def test_model(send):
    assert send(data={**MOCK_CLIENT_INPUT, "phone_model": "unknown"}).status_code == 409


def test_no_key(send, monkeypatch):
    monkeypatch.setenv("AUDIT_MODE", "real")
    assert send().status_code == 503


def test_mock_blocks_images(send, monkeypatch):
    monkeypatch.setenv("AUDIT_MODE", "mock")
    assert send().status_code == 503


def test_sdk_boundary(send, monkeypatch):
    monkeypatch.setenv("AUDIT_MODE", "real")
    monkeypatch.setenv("GEMINI_API_KEY", "offline-test")
    with patch("backend.ai_engine.vision_auditor._get_client") as fake:
        generate = fake.return_value.models.generate_content
        # Mock retains its call arguments. Consume the image data like the SDK
        # and release file handles before TemporaryDirectory cleanup on Windows.
        replies = iter((dict(MOCK_AI_EXTERIOR_RESULT,is_valid_phone_image=True,error_reason=None), MOCK_AI_BATTERY_RESULT))
        seen = []
        image_counts = []
        from backend.services import image_audit
        original_save = image_audit.save_image
        def track_save(*args, **kwargs):
            path = original_save(*args, **kwargs)
            seen.append(path)
            return path

        def offline_generate(*, contents, **kwargs):
            images = contents[1:]
            image_counts.append(len(images))
            try:
                for image in images:
                    image.load()
                    assert image.width > 0 and image.height > 0
            finally:
                for image in images:
                    image.close()
            return SimpleNamespace(text=json.dumps(next(replies)))

        generate.side_effect = offline_generate
        with patch("backend.services.image_audit.save_image",side_effect=track_save):
            response = send()
        assert generate.call_count == 2 and image_counts == [4,1]
        assert response.status_code == 200, response.text[:400]
        assert [p.stem for p in seen] == ["front", "back", "left", "right", "battery"]
        assert not seen[0].parent.exists()
        assert response.json()["suggested_price"] == 8965000
        assert response.headers["X-Audit-Mode"] == "real"


def test_cleanup_on_error(send, monkeypatch):
    monkeypatch.setenv("AUDIT_MODE", "real")
    monkeypatch.setenv("GEMINI_API_KEY", "offline-test")
    with patch("backend.ai_engine.analyze_phone_images", side_effect=RuntimeError("secret")) as ai:
        response = send()
        assert response.status_code == 502 and "secret" not in response.text
        exterior, settings = ai.call_args.args
        assert [Path(p).stem for p in exterior + settings] == ["front","back","left","right","battery"]
        assert not Path(settings[0]).parent.exists()
