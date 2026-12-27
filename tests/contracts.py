# tests/contracts.py
# FILE HỢP ĐỒNG DỮ LIỆU DÙNG CHUNG CHO CẢ 3 THÀNH VIÊN

# 1. Dữ liệu từ Frontend (KTPM) + Test phần cứng (KHMT 2) gửi lên Backend
MOCK_CLIENT_INPUT = {
    "phone_model": "iPhone 13 128GB",
    "screen_touch_ok": True,          # True = cảm ứng mượt, False = liệt điểm
    "screen_dead_pixel": False,       # True = có điểm chết/ám màn
    "speaker_mic_ok": True,           # True = loa/mic bình thường
    "gyro_gps_ok": True               # True = cảm biến hoạt động
}

# 2. Dữ liệu từ AI Soi vỏ 4 góc (KHMT 1) trả về cho KHMT 2
MOCK_AI_EXTERIOR_RESULT = {
    "grade": "B",                     # Chỉ nhận: "A", "B", hoặc "C"
    "defects": [
        "Trầy xước nhẹ ở viền dưới gần cổng sạc",
        "Mặt lưng có 1 vết xước lông mèo nhỏ"
    ],
    "confidence": 0.92
}

# 3. Dữ liệu từ AI Đọc Pin, Linh kiện & Log lỗi iPhone (KHMT 1 - Bạn) trả về cho KHMT 2
MOCK_AI_BATTERY_RESULT = {
    "battery_health_percent": 82,     # Số nguyên từ 0 - 100 (hoặc None nếu không đọc được)
    "is_genuine_parts": True,         # False nếu hiện "Linh kiện không xác định"
    "has_panic_full": False,          # True nếu ảnh Dữ liệu phân tích có dòng panic-full
    "has_reset_counter": True,        # True nếu ảnh Dữ liệu phân tích có dòng ResetCounter
    "raw_warning_text": "Ghi nhận nhật ký ResetCounter (cần kiểm tra chi tiết Boot failure count)"
}

# 4. Dữ liệu trọn gói từ Backend (KHMT 2) trả về cho Web (KTPM) hiển thị
MOCK_FINAL_API_RESPONSE = {
    "audit_id": "RT-20261207-000000000001",
    "phone_model": "iPhone 13 128GB",
    "original_market_price": 10500000,
    "suggested_price": 8965000,
    "price_deductions": [{'reason': 'Ngoại quan Grade B · 7% giá tham chiếu', 'amount': -735000}, {'reason': 'Pin còn 82% · 8/10 chi phí thay pin', 'amount': -800000}],
    "overall_grade": "B",
    "exterior_defects": MOCK_AI_EXTERIOR_RESULT["defects"].copy(),
    "battery_health": 82,
    "is_genuine_parts": True,
    "hardware_summary": 'Tự khai / mẫu · Cảm ứng: Đạt; Màn hình: Đạt; Loa/Mic: Đạt; Cảm biến/định vị: Đạt',
    "system_log_note": "Ghi nhận nhật ký ResetCounter (cần kiểm tra chi tiết Boot failure count)",
    "co2_saved_kg": 68.5,
    "qr_code_base64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
    "ai_advice": 'Chưa đủ cơ sở xếp mức tái sử dụng. Cần đối chiếu ResetCounter với Boot failure count. DEMO · Giá và CO₂ theo dữ liệu mẫu. AI mẫu. Dòng máy mẫu, chưa xác thực thiết bị.'
}

# valuation chỉ có trong luồng báo giá trực tiếp. qr_code_base64 ở trên là ảnh mẫu.

# v4.1 · Giao diện nội bộ giữa Vision và backend, giữ fixture v4.0 cho replay.
VISION_DEVICE_OK = {
    "is_valid_phone_image": True, "error_reason": None,
    "device_model": "iPhone 13", "storage_gb": 128,
}
VISION_EXTERIOR_OK = {
    **MOCK_AI_EXTERIOR_RESULT, "is_valid_phone_image": True,
    "error_reason": None, "visual_brand": "Apple",
}
VISION_REJECTED = {"is_valid_phone_image": False, "error_reason": "Ảnh bị lóa, không thấy máy."}
