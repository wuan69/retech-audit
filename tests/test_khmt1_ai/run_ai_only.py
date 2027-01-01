import json
import os
import sys

# Thêm thư mục gốc dự án vào sys.path để import được backend và tests
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.ai_engine.image_validator import validate_image
from backend.ai_engine.vision_auditor import audit_exterior, audit_battery_ocr
from tests.contracts import MOCK_AI_EXTERIOR_RESULT, MOCK_AI_BATTERY_RESULT


def test_phone_folder(folder_path: str):
    print(f"=== KIỂM TRA BỘ ẢNH: {folder_path} ===\n")

    exterior_files = ["front.jpg", "back.jpg", "left.jpg", "right.jpg"]
    exterior_paths = [os.path.join(folder_path, f) for f in exterior_files]

    # 1. Chạy OpenCV kiểm tra chất lượng từng ảnh ngoại quan
    print("--- 1. Kiểm tra độ nét & độ sáng (OpenCV) ---")
    for path in exterior_paths:
        # để thêm cho phép ảnh màn hình (quang)
        # res = validate_image(path)
        is_screen = any(k in os.path.basename(path).lower() for k in ("battery", "analytics", "info"))
        res = validate_image(path, is_screenshot=is_screen)
        status = "ĐẠT" if res["is_valid"] else "LOẠI"
        print(f"[{status}] {os.path.basename(path)}: {res['reason']} (Nét: {res['blur_score']}, Sáng: {res['brightness']})")

    # 2. Chạy Gemini Vision soi ngoại quan 4 góc
    print("\n--- 2. AI Soi lỗi ngoại quan 4 góc (Gemini Vision) ---")
    ext_result = audit_exterior(exterior_paths)
    print(json.dumps(ext_result, ensure_ascii=False, indent=2))

    # Kiểm tra khớp key với contracts.py
    missing_ext = set(MOCK_AI_EXTERIOR_RESULT.keys()) - set(ext_result.keys())
    assert not missing_ext, f"Thiếu key ngoại quan so với contracts.py: {missing_ext}"
    print("[OK] Kết quả ngoại quan khớp 100% với contracts.py!")

    # 3. Chạy Gemini OCR đọc ảnh Pin & Log hệ thống (nếu có analytics.png)
    print("\n--- 3. AI Đọc tình trạng Pin & Log hệ thống (Gemini OCR) ---")
    setting_paths = [os.path.join(folder_path, "battery.jpg")]
    analytics_path = os.path.join(folder_path, "analytics.png")
    if os.path.exists(analytics_path):
        setting_paths.append(analytics_path)

    bat_result = audit_battery_ocr(setting_paths)
    print(json.dumps(bat_result, ensure_ascii=False, indent=2))

    # Kiểm tra khớp key với contracts.py
    missing_bat = set(MOCK_AI_BATTERY_RESULT.keys()) - set(bat_result.keys())
    assert not missing_bat, f"Thiếu key pin/log so với contracts.py: {missing_bat}"
    print("[OK] Kết quả Pin/Log khớp 100% với contracts.py!")


if __name__ == "__main__":
    sample_dir = os.path.join(ROOT_DIR, "tests", "sample_phones", "phone_01")
    test_phone_folder(sample_dir)