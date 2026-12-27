# ---
import json
import os
from typing import Annotated, Literal, Optional
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel, Field, ValidationError, StrictBool

load_dotenv()
MODEL_ID = "gemini-3.5-flash-lite"

def _vision_result(text, schema):
    """Allow a refusal without fabricated device/grade fields, also for v4.0."""
    raw = json.loads(text)
    if not isinstance(raw, dict):
        raise ValueError("Invalid Vision response")
    if "is_valid" in raw:
        old = raw.pop("is_valid")
        if "is_valid_phone_image" in raw and raw["is_valid_phone_image"] is not old:
            raise ValueError("Conflicting Vision status")
        raw["is_valid_phone_image"] = old
    valid = raw.get("is_valid_phone_image")
    reason = raw.get("error_reason")
    if type(valid) is not bool or (reason is not None and not isinstance(reason,str)) or (valid and reason and reason.strip()):
        raise ValueError("Invalid Vision status")
    if not valid:
        return {"is_valid_phone_image":False, "error_reason":reason}
    fields = ("device_model","storage_gb") if schema is DeviceInfoSchema else ("confidence","grade","defects")
    if any(raw.get(k) is None for k in fields):
        return {"is_valid_phone_image":False, "error_reason":"Ảnh thiếu thông tin kiểm định. Hãy chụp lại."}
    try:
        return schema.model_validate(raw).model_dump()
    except ValidationError:
        if schema is DeviceInfoSchema:
            return {"is_valid_phone_image": False, "error_reason": "Cần ảnh rõ tên máy và tổng dung lượng."}
        raise


class ExteriorAuditSchema(BaseModel):
    visual_brand: Optional[Literal["Apple","Samsung","Google","OPPO","realme","Xiaomi","vivo","HONOR"]] = Field(
        default=None, description="Thương hiệu nhìn rõ trên vỏ. Không chắc thì trả null."
    )
    is_valid_phone_image: StrictBool = Field(
        description="True nếu các ảnh đúng là ảnh điện thoại đủ rõ để kiểm định. False nếu là đồ vật khác, ảnh quá mờ/lóa hoặc không thấy máy.",
    )
    error_reason: Optional[str] = Field(
        default=None,
        description="Lý do ngắn gọn bằng tiếng Việt nếu ảnh không hợp lệ (null nếu hợp lệ).",
    )
    grade: Optional[Literal["A", "B", "C"]] = Field(default=None,
        description="A: Đẹp như mới, không trầy xước đáng kể; B: Trầy xước nhẹ hoặc cấn nhỏ ở viền/lưng; C: Nứt kính, móp nặng hoặc trầy xước sâu nhiều chỗ."
    )
    defects: Optional[list[str]] = Field(default=None,
        description="Danh sách các vết trầy xước, nứt vỡ, cấn móp phát hiện được trên 4 góc máy (bằng tiếng Việt ngắn gọn). Trả về list rỗng nếu máy đẹp hoàn hảo."
    )
    confidence: Optional[Annotated[float, Field(ge=0.0, le=1.0)]] = Field(default=None,
        description="Độ tự tin của đánh giá từ 0.0 đến 1.0"
    )

class BatteryAndLogSchema(BaseModel):
    battery_health_percent: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
        description="Phần trăm Dung lượng tối đa của pin (số nguyên 0-100). BẮT BUỘC trả về null nếu không đọc được hoặc ảnh bị mờ/che, KHÔNG được điền 0.",
    )
    is_genuine_parts: bool = Field(
        description="True nếu linh kiện bình thường/chính hãng. False nếu thấy cảnh báo 'Linh kiện không xác định' hoặc 'Unknown Part'."
    )
    has_panic_full: bool = Field(
        description="True nếu trong ảnh Dữ liệu phân tích có xuất hiện từ khóa 'panic-full'."
    )
    has_reset_counter: bool = Field(
        description="True nếu trong ảnh Dữ liệu phân tích có xuất hiện từ khóa 'ResetCounter'."
    )
    raw_warning_text: Optional[str] = Field(
        default=None,
        description="Tóm tắt ngắn gọn cảnh báo pin, linh kiện hoặc log hệ thống phát hiện được bằng tiếng Việt (null nếu hoàn toàn bình thường).",
    )

class DeviceInfoSchema(BaseModel):
    is_valid_phone_image: StrictBool = Field(
        description="True nếu ảnh đúng là màn hình Cài đặt -> Giới thiệu thiết bị đủ rõ để đọc. False nếu không phải ảnh thông tin điện thoại hoặc bị mờ/thiếu thông tin.",
    )
    error_reason: Optional[str] = Field(
        default=None,
        description="Lý do ngắn gọn bằng tiếng Việt nếu ảnh không hợp lệ (null nếu hợp lệ).",
    )
    device_model: Optional[str] = Field(default=None,
        description=(
            "Tên thương mại của dòng máy (ví dụ: 'iPhone 13', 'POCO F2 Pro', 'OPPO A2 5G'). "
            "TUYỆT ĐỐI không kèm dung lượng GB/TB và không lấy tên người dùng tự đặt."
        )
    )
    storage_gb: Optional[int] = Field(default=None,
        strict=True, ge=1,
        le=16384,
        description="Tổng dung lượng bộ nhớ tính bằng GB (64, 128, 256, 512, 1024...).",
    )


def _get_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Chưa tìm thấy GEMINI_API_KEY trong file .env!")
    return genai.Client(api_key=api_key)


def audit_exterior(image_paths: list[str]) -> dict:
    """Nhận danh sách đường dẫn 4 ảnh vỏ máy và trả về dict đầy đủ kết quả."""
    client = _get_client()
    pil_images = []
    for path in image_paths:
        if os.path.exists(path):
            with Image.open(path) as im:
                pil_images.append(im.copy())

    if not pil_images:
        raise FileNotFoundError("Không tìm thấy ảnh hợp lệ nào để kiểm định ngoại quan.")

    prompt = (
        "Bạn là chuyên gia kiểm định ngoại quan điện thoại cũ thực chiến. "
        "QUY TẮC KIỂM TRA HỢP LỆ TRƯỚC KHI CHẤM ĐIỂM:\n"
        "- Nếu ảnh KHÔNG PHẢI điện thoại (đồ vật khác, người, phong cảnh, màn hình chụp tài liệu...) "
        "hoặc quá mờ/lóa không thể quan sát tình trạng máy: đặt is_valid_phone_image = false "
        "và ghi rõ lý do vào error_reason, trả null cho các trường không đánh giá được.\n"
        "- Nếu hợp lệ: đặt is_valid_phone_image = true, error_reason = null, sau đó quan sát kỹ các góc máy, "
        "phân loại Grade A (đẹp 98-99%), Grade B (xước/cấn nhẹ), Grade C (nứt kính, móp nặng, trầy sâu) "
        "và liệt kê rõ từng lỗi bằng tiếng Việt."
    )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=[prompt, *pil_images],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ExteriorAuditSchema,
            temperature=0.1,
        ),
    )

    return _vision_result(response.text, ExteriorAuditSchema)


def audit_battery_ocr(screenshot_paths: list[str]) -> dict:
    """OCR đọc Tình trạng Pin, Lịch sử Linh kiện & Dữ liệu phân tích."""
    client = _get_client()
    pil_images = []
    for path in screenshot_paths:
        if os.path.exists(path):
            with Image.open(path) as im:
                pil_images.append(im.copy())

    if not pil_images:
        raise FileNotFoundError("Không tìm thấy ảnh chụp màn hình cài đặt nào.")

    prompt = (
        "Bạn là kỹ thuật viên kiểm tra phần mềm và linh kiện iPhone/Android. "
        "Hãy đọc thông tin từ các ảnh chụp màn hình Cài đặt được cung cấp:\n"
        "1. Trích xuất con số % Dung lượng tối đa (Maximum Capacity) của Pin. "
        "Nếu KHÔNG thấy số % pin hoặc ảnh bị mờ/che khuất, BẮT BUỘC trả về null, TUYỆT ĐỐI KHÔNG điền 0.\n"
        "2. Kiểm tra xem có thông báo thay thế linh kiện hay 'Linh kiện không xác định' (Unknown Part) không.\n"
        "3. Nếu có ảnh danh sách Dữ liệu phân tích (Analytics Data), kiểm tra xem có dòng chữ 'panic-full' hoặc 'ResetCounter' không. "
        "Nếu có 'panic-full', ghi chú cảnh báo lỗi cấp hệ thống (kernel panic). "
        "Nếu chỉ có 'ResetCounter', ghi chú cần mở chi tiết xem Boot failure count."
    )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=[prompt, *pil_images],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=BatteryAndLogSchema,
            temperature=0.0,
        ),
    )

    raw = json.loads(response.text)
    if isinstance(raw, dict) and any(raw.get(k, True) is not True for k in ("is_valid_phone_image","is_valid")):
        return {"is_valid_phone_image":False,"error_reason":raw.get("error_reason")}
    return BatteryAndLogSchema.model_validate(raw).model_dump()


def analyze_phone_images(exterior_paths: list[str], battery_paths: list[str]) -> dict:
    """Giữ đầy đủ 100% key từ cả audit_exterior và audit_battery_ocr."""
    exterior = audit_exterior(exterior_paths)
    if (exterior.get("is_valid_phone_image") is False or exterior.get("is_valid") is False
            or exterior.get("error_reason") or exterior.get("confidence") == 0):
        return {"exterior": exterior, "battery": None}
    return {"exterior": exterior, "battery": audit_battery_ocr(battery_paths)}


def audit_device_info(image_path: str) -> dict:
    """Đọc ảnh chụp màn hình Cài đặt -> Giới thiệu thiết bị (About)."""
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Không tìm thấy ảnh giới thiệu thiết bị tại: {image_path}")

    client = _get_client()
    with Image.open(image_path) as im:
        pil_image = im.copy()

    prompt = (
        "Bạn là kỹ thuật viên kiểm tra thông tin thiết bị di động từ ảnh chụp màn hình "
        "Cài đặt -> Giới thiệu (About).\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. Nếu ảnh KHÔNG PHẢI màn hình Cài đặt -> Giới thiệu thiết bị hoặc quá mờ/thiếu thông tin: "
        "đặt is_valid_phone_image = false, ghi lý do vào error_reason, trả null cho dữ liệu thiếu. Nếu hợp lệ đặt is_valid_phone_image = true và error_reason = null.\n"
        "2. TUYỆT ĐỐI BỎ QUA tên người dùng tự đặt ở mục 'Tên thiết bị' (ví dụ: 'Tấn Nhàng', 'iPhone của Nam').\n"
        "3. Ưu tiên đọc theo thứ tự:\n"
        "   - iPhone: đọc dòng 'Tên kiểu máy' (Model Name).\n"
        "   - Android: đọc 'Kiểu máy / Model' (ví dụ: PJU110, SM-S918B) hoặc mã ROM (ví dụ: 14.0.1.0(SJKMIXM)) "
        "kết hợp thông số phần cứng (chip, Android/MIUI/ColorOS) để suy ra tên thương mại gốc.\n"
        "4. device_model: chỉ ghi tên dòng máy, KHÔNG ghi kèm GB/TB hay mã vùng (như VN/A).\n"
        "5. storage_gb: đọc TỔNG dung lượng bộ nhớ (mẫu số sau dấu /, ví dụ '123.9 GB / 256 GB' -> 256; '1 TB' -> 1024)."
    )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=[prompt, pil_image],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DeviceInfoSchema,
            temperature=0.0,
        ),
    )

    return _vision_result(response.text, DeviceInfoSchema)