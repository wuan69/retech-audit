import os
import cv2


def validate_image(
    image_path: str,
    min_blur_score: float = 6.0,
    min_brightness: float = 40.0,
    max_brightness: float = 235.0,
    is_screenshot: bool = False,
) -> dict:
    # kiểm tra coi link đã hợp lệ chưa
    if not os.path.exists(image_path):
        return {
            "is_valid": False,
            "reason": f"Không tìm thấy file ảnh tại: {image_path}",
            "blur_score": 0.0,
            "brightness": 0.0,
        }
    img = cv2.imread(image_path)
    if img is None:
        return {
            "is_valid": False,
            "reason": "File không phải định dạng ảnh hợp lệ hoặc bị hỏng.",
            "blur_score": 0.0,
            "brightness": 0.0,
        }

    # Nếu là ảnh chụp màn hình (battery, analytics, info) -> bỏ qua check sáng/tối
    if is_screenshot:
        h, w = img.shape[:2]
        if h < 200 or w < 200:
            return {
                "is_valid": False,
                "reason": "Ảnh chụp màn hình có độ phân giải quá thấp.",
                "blur_score": 0.0,
                "brightness": 0.0,
            }
        return {
            "is_valid": True,
            "reason": "Ảnh chụp màn hình hợp lệ.",
            "blur_score": 0.0,
            "brightness": 0.0,
        }

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Tính độ sắc nét (thấp = mờ)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    # check độ sáng (0 đen ,255 sáng)
    brightness = float(gray.mean())

    # dò điều kiện
    if blur_score < min_blur_score:
        return {
            "is_valid": False,
            "reason": f"Ảnh bị mờ nhòe (độ nét {blur_score:.1f} < {min_blur_score}). Vui lòng lau camera và chụp lại.",
            "blur_score": round(blur_score, 2),
            "brightness": round(brightness, 2),
        }

    if brightness < min_brightness:
        return {
            "is_valid": False,
            "reason": f"Ảnh quá tối (độ sáng {brightness:.1f} < {min_brightness}). Vui lòng chụp ở nơi đủ sáng.",
            "blur_score": round(blur_score, 2),
            "brightness": round(brightness, 2),
        }

    if brightness > max_brightness:
        return {
            "is_valid": False,
            "reason": f"Ảnh bị chói lóa (độ sáng {brightness:.1f} > {max_brightness}). Tránh ánh đèn chiếu thẳng vào máy.",
            "blur_score": round(blur_score, 2),
            "brightness": round(brightness, 2),
        }

    return {
        "is_valid": True,
        "reason": "Ảnh đạt chuẩn chất lượng.",
        "blur_score": round(blur_score, 2),
        "brightness": round(brightness, 2),
    }