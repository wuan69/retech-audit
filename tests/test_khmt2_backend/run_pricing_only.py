"""Run from root: python -m tests.test_khmt2_backend.run_pricing_only."""
import base64
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tests.contracts import MOCK_CLIENT_INPUT, MOCK_AI_EXTERIOR_RESULT, MOCK_AI_BATTERY_RESULT
from backend.services.pricing_engine import calculate_final_audit
from backend.services.qr_generator import generate_passport_card

if __name__ == "__main__":
    result = calculate_final_audit(MOCK_CLIENT_INPUT, MOCK_AI_EXTERIOR_RESULT, MOCK_AI_BATTERY_RESULT)
    qr = result.pop("qr_code_base64")
    target = Path(__file__).with_name("test_qr.png")
    target.write_bytes(base64.b64decode(qr.split(",", 1)[1], validate=True))
    card_payload = {**result, "qr_code_base64": "data:image/png;base64," + base64.b64encode(target.read_bytes()).decode("ascii")}
    card = generate_passport_card(card_payload, Path(__file__).with_name("test_passport.png"))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"QR: {target}")
    print(f"Passport card: {card}")
