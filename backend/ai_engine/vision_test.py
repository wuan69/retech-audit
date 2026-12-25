# import os
# from dotenv import load_dotenv
# from PIL import Image
# from pydantic import BaseModel, Field
# from google import genai
# from google.genai import types
# from typing import Annotated, Literal, Optional

# load_dotenv()
# MODEL_ID = "gemini-3.5-flash-lite"
# # bên ngoài
# class ExteriorAuditSchema(BaseModel):
#     grade: Literal["A", "B", "C"] = Field(
#         description="A: Đẹp như mới, không trầy xước đáng kể; B: Trầy xước nhẹ hoặc cấn nhỏ ở viền/lưng; C: Nứt kính, móp nặng hoặc trầy xước sâu nhiều chỗ."
#     )
#     defects: list[str] = Field(
#         description="Danh sách các vết trầy xước, nứt vỡ, cấn móp phát hiện được trên 4 góc máy (bằng tiếng Việt ngắn gọn). Trả về list rỗng nếu máy đẹp hoàn hảo."
#     )
#     # *
#     confidence: Annotated[float, Field(ge=0.0, le=1.0)] = Field(
#         description="Độ tự tin của đánh giá từ 0.0 đến 1.0"
#     )
# # Bên trong
# class BatteryAndLogSchema(BaseModel):
#     battery_health_percent: Optional[int] = Field(
#         default=None,
#         description="Phần trăm Dung lượng tối đa của pin (số nguyên 0-100). Trả về null nếu không đọc được."
#     )
#     is_genuine_parts: bool = Field(
#         description="True nếu linh kiện bình thường/chính hãng. False nếu thấy cảnh báo 'Linh kiện không xác định' hoặc 'Unknown Part'."
#     )
#     has_panic_full: bool = Field(
#         description="True nếu trong ảnh Dữ liệu phân tích có xuất hiện từ khóa 'panic-full'."
#     )
#     has_reset_counter: bool = Field(
#         description="True nếu trong ảnh Dữ liệu phân tích có xuất hiện từ khóa 'ResetCounter'."
#     )
#     raw_warning_text: Optional[str] = Field(
#         default=None,
#         description="Tóm tắt ngắn gọn cảnh báo pin, linh kiện hoặc log hệ thống phát hiện được bằng tiếng Việt (null nếu hoàn toàn bình thường)."
#     )

# def _get_client() -> genai.Client:
#     api_key = os.getenv("GEMINI_API_KEY")
#     if not api_key:
#         raise ValueError("Chưa tìm thấy GEMINI_API_KEY trong file .env!")
#     return genai.Client(api_key=api_key)

# # --- 2. Hàm soi ngoại quan 4 góc vỏ máy ---
# def audit_exterior(image_paths: list[str]) -> dict:
#     """
#     Nhận danh sách đường dẫn 4 ảnh vỏ máy (mặt trước, mặt sau, cạnh trái, cạnh phải)
#     và trả về dict khớp MOCK_AI_EXTERIOR_RESULT.
#     """
#     client = _get_client()
#     pil_images = [Image.open(path) for path in image_paths if os.path.exists(path)]

#     if not pil_images:
#         raise FileNotFoundError("Không tìm thấy ảnh hợp lệ nào để kiểm định ngoại quan.")

#     prompt = (
#         "Bạn là chuyên gia kiểm định ngoại quan điện thoại cũ thực chiến. "
#         "Hãy quan sát kỹ các bức ảnh chụp các góc của chiếc điện thoại này. "
#         "Tìm mọi vết trầy xước màn hình, xước lông mèo mặt lưng, cấn móp viền kim loại hoặc nứt vỡ kính. "
#         "Phân loại ngoại quan theo đúng 3 cấp độ: "
#         "Grade A (đẹp keng 98-99%, không xước cấn đáng kể), "
#         "Grade B (có vết xước nhẹ hoặc cấn nhỏ do sử dụng), "
#         "Grade C (nứt kính, móp nặng, trầy sâu). "
#         "Liệt kê rõ từng lỗi phát hiện được bằng tiếng Việt."
#     )

#     response = client.models.generate_content(
#         model=MODEL_ID,
#         contents=[prompt, *pil_images],
#         config=types.GenerateContentConfig(
#             response_mime_type="application/json",
#             response_schema=ExteriorAuditSchema,
#             temperature=0.1,
#         ),
#     )

#     result = ExteriorAuditSchema.model_validate_json(response.text)
#     return result.model_dump()


# # --- 3. Hàm OCR đọc Tình trạng Pin, Lịch sử Linh kiện & Dữ liệu phân tích ---
# def audit_battery_ocr(screenshot_paths: list[str]) -> dict:
#     """
#     Nhận danh sách ảnh chụp màn hình Cài đặt (Tình trạng pin, Giới thiệu linh kiện, và Dữ liệu phân tích nếu có)
#     và trả về dict khớp MOCK_AI_BATTERY_RESULT.
#     """
#     client = _get_client()
#     pil_images = [Image.open(path) for path in screenshot_paths if os.path.exists(path)]

#     if not pil_images:
#         raise FileNotFoundError("Không tìm thấy ảnh chụp màn hình cài đặt nào.")

#     prompt = (
#         "Bạn là kỹ thuật viên kiểm tra phần mềm và linh kiện iPhone/Android. "
#         "Hãy đọc thông tin từ các ảnh chụp màn hình Cài đặt được cung cấp:\n"
#         "1. Trích xuất con số % Dung lượng tối đa (Maximum Capacity) của Pin.\n"
#         "2. Kiểm tra xem có thông báo thay thế linh kiện hay 'Linh kiện không xác định' (Unknown Part) không.\n"
#         "3. Nếu có ảnh danh sách Dữ liệu phân tích (Analytics Data), kiểm tra xem có dòng chữ 'panic-full' hoặc 'ResetCounter' không. "
#         "Nếu có 'panic-full', ghi chú cảnh báo lỗi cấp hệ thống (kernel panic). "
#         "Nếu chỉ có 'ResetCounter', ghi chú cần mở chi tiết xem Boot failure count."
#     )

#     response = client.models.generate_content(
#         model=MODEL_ID,
#         contents=[prompt, *pil_images],
#         config=types.GenerateContentConfig(
#             response_mime_type="application/json",
#             response_schema=BatteryAndLogSchema,
#             temperature=0.0,
#         ),
#     )

#     result = BatteryAndLogSchema.model_validate_json(response.text)
#     return result.model_dump()

# def analyze_phone_images(exterior_paths: list[str], battery_paths: list[str]) -> dict:
#     return {
#         "exterior": audit_exterior(exterior_paths),
#         "battery": audit_battery_ocr(battery_paths),
#     }
# class DeviceInfoSchema(BaseModel):
#     device_model: str = Field(
#         description=(
#             "Tên thương mại của dòng máy (ví dụ: 'iPhone 13', 'POCO F2 Pro', 'OPPO A2 5G'). "
#             "TUYỆT ĐỐI không kèm dung lượng GB/TB và không lấy tên người dùng tự đặt."
#         )
#     )
#     storage_gb: int = Field(
#         ge=1,
#         le=16384,
#         description="Tổng dung lượng bộ nhớ tính bằng GB (64, 128, 256, 512, 1024...)."
#     )


# def audit_device_info(image_path: str) -> dict:
#     """
#     Đọc ảnh chụp màn hình Cài đặt -> Giới thiệu thiết bị (About).
#     Trả về đúng chuẩn Identity của device_session.py: {'device_model': str, 'storage_gb': int}.
#     """
#     if not os.path.exists(image_path):
#         raise FileNotFoundError(f"Không tìm thấy ảnh giới thiệu thiết bị tại: {image_path}")

#     client = _get_client()
#     with Image.open(image_path) as im:
#         pil_image = im.copy()

#     prompt = (
#         "Bạn là kỹ thuật viên kiểm tra thông tin thiết bị di động từ ảnh chụp màn hình "
#         "Cài đặt -> Giới thiệu (About).\n"
#         "QUY TẮC BẮT BUỘC:\n"
#         "1. TUYỆT ĐỐI BỎ QUA tên người dùng tự đặt ở mục 'Tên thiết bị' (ví dụ: 'Tấn Nhàng', 'iPhone của Nam').\n"
#         "2. Ưu tiên đọc theo thứ tự:\n"
#         "   - iPhone: đọc dòng 'Tên kiểu máy' (Model Name).\n"
#         "   - Android: đọc 'Kiểu máy / Model' (ví dụ: PJU110, SM-S918B) hoặc mã ROM (ví dụ: 14.0.1.0(SJKMIXM)) "
#         "kết hợp thông số phần cứng (chip, Android/MIUI/ColorOS) để suy ra tên thương mại gốc.\n"
#         "3. device_model: chỉ ghi tên dòng máy, KHÔNG ghi kèm GB/TB hay mã vùng (như VN/A).\n"
#         "4. storage_gb: đọc TỔNG dung lượng bộ nhớ (mẫu số sau dấu /, ví dụ '123.9 GB / 256 GB' -> 256; '1 TB' -> 1024)."
#     )

#     response = client.models.generate_content(
#         model=MODEL_ID,
#         contents=[prompt, pil_image],
#         config=types.GenerateContentConfig(
#             response_mime_type="application/json",
#             response_schema=DeviceInfoSchema,
#             temperature=0.0,
#         ),
#     )

#     result = DeviceInfoSchema.model_validate_json(response.text)
#     return result.model_dump()
