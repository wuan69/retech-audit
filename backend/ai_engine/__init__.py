from .image_validator import validate_image
from .vision_auditor import audit_exterior, audit_battery_ocr


def analyze_phone_images(exterior_paths: list[str], setting_paths: list[str]) -> dict:
    """
    1. Kiểm tra chất lượng 4 ảnh ngoại quan bằng OpenCV.
    2. Chạy Gemini Vision chấm ngoại quan + OCR pin/log.
    """
    for path in exterior_paths:
        check = validate_image(path)
        if not check["is_valid"]:
            raise ValueError(f"Ảnh không đạt chuẩn ({path}): {check['reason']}")

    exterior_result = audit_exterior(exterior_paths)
    battery_result = audit_battery_ocr(setting_paths)

    return {
        "exterior": exterior_result,
        "battery": battery_result,
    }