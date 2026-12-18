"""Local multipart check, never selects real mode."""
import base64
import io
import json
import os
from unittest.mock import patch

import zxingcpp
from fastapi.testclient import TestClient
from PIL import Image

from backend.main import app
from backend.services.image_audit import FIELDS, SAMPLE
from backend.services.qr_generator import build_passport_text
from tests.contracts import MOCK_CLIENT_INPUT, MOCK_FINAL_API_RESPONSE


def files():
    return {k: (k + ".jpg", (SAMPLE / (k + ".jpg")).read_bytes(), "image/jpeg") for k in FIELDS}


def run():
    with patch.dict(os.environ, AUDIT_MODE="replay"), TestClient(app) as client:
        client.headers["X-Device-Session"]=client.post("/api/v1/device-session").json()["session_id"]
        response = client.post("/api/v1/audit/images", files=files(),
                               data={"client_input": json.dumps(MOCK_CLIENT_INPUT)})
    if response.status_code != 200:
        raise RuntimeError(f"HTTP {response.status_code} {response.text}")
    result = response.json()
    assert response.headers["X-Audit-Mode"] == "replay"
    assert set(result) == set(MOCK_FINAL_API_RESPONSE)
    assert (result["overall_grade"], result["battery_health"], result["suggested_price"]) == ("B", 68, 8765000)
    raw = base64.b64decode(result["qr_code_base64"].split(",")[1])
    with Image.open(io.BytesIO(raw)) as image:
        qr = zxingcpp.read_barcode(image)
        assert qr and qr.bytes == build_passport_text(result).encode()
    print("PASS | HTTP 200 | replay phone_01 | Grade B | 68% | 8.765.000 VND | QR OK")
    print(result["ai_advice"])
    return result


if __name__ == "__main__":
    run()
