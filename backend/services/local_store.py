# quang là người thêm để lưu tạm thay cho db
import json
import re
from pathlib import Path

STORE_DIR = Path(__file__).resolve().parents[1] / "data" / "audits"
AUDIT_ID_PATTERN = re.compile(r"^RT-\d{8}-[A-F0-9]{12}$")


def save_audit(record: dict) -> str:
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    audit_id = str(record["audit_id"])
    path = STORE_DIR / f"{audit_id}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return audit_id


def get_audit(audit_id: str) -> dict | None:
    if not AUDIT_ID_PATTERN.match(audit_id):
        return None
    path = STORE_DIR / f"{audit_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))