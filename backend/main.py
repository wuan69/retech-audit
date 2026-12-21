"""KHMT2 demo pricing with JSON mock or explicit image processing."""
import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Response, Header
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from backend.schemas import ClientInput, FinalAuditResponse
from backend.services.pricing_engine import calculate_final_audit, UnknownPhoneModel, PriceDataError, DEMO_CSV
from tests.contracts import MOCK_AI_EXTERIOR_RESULT, MOCK_AI_BATTERY_RESULT
#quang thêm
from tempfile import TemporaryDirectory
from backend.services.image_audit import save_image
from backend.services.local_store import get_audit, save_audit
# 
ROOT = Path(__file__).resolve().parents[1]
from dotenv import load_dotenv
from fastapi import File, Form, UploadFile
from pydantic import ValidationError
from backend.services.image_audit import process_images
from backend.services import device_session
from backend.services.passports import issue, passport
load_dotenv(ROOT / ".env")
app = FastAPI(title="ReTech Audit | KHMT2 DEMO", version="1.5.0", description="Giá demo. JSON dùng mock. Ảnh dùng replay hoặc real theo cấu hình server.")
app.include_router(device_session.router)
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type","X-Device-Session"], expose_headers=["X-Audit-Mode","X-Passport-Path"])
app.mount("/frontend/assets", StaticFiles(directory=ROOT / "frontend/assets"), name="hardware-assets")

@app.get("/", include_in_schema=False)
def home():
    # return RedirectResponse("/tests/test_khmt2_backend/test_hardware.html")
    # quang sửa
    return FileResponse(ROOT / "frontend" / "index.html")
    
@app.get("/tests/test_khmt2_backend/test_hardware.html", include_in_schema=False)
def hardware_page():
    return FileResponse(ROOT / "tests/test_khmt2_backend/test_hardware.html")

@app.get("/health")
def health():
    mode = os.getenv("AUDIT_MODE", "mock")
    return {"status": "ok", "audit_mode": mode,
            "device_ocr_ready": mode == "real" and device_session.ocr_ready()}

@app.post("/api/v1/audit", response_model=FinalAuditResponse)
def audit(data: ClientInput, response: Response, share: bool = False,
          session: str | None = Header(None, alias="X-Device-Session")):
    if os.getenv("AUDIT_MODE", "mock") != "mock":
        raise HTTPException(503, "Hãy dùng POST /api/v1/audit/images khi chạy replay hoặc real.")
    data = device_session.bind(data, session, "mock")
    response.headers["X-Audit-Mode"] = "mock"
    try:
        # return issue(calculate_final_audit(data.model_dump(), MOCK_AI_EXTERIOR_RESULT, MOCK_AI_BATTERY_RESULT, price_csv=DEMO_CSV), response, share)
    # quang sửa
        # 1. Tính toán & cấp hộ chiếu QR, gán vào biến result thay vì return luôn
        result = issue(
            calculate_final_audit(
                data.model_dump(), MOCK_AI_EXTERIOR_RESULT, MOCK_AI_BATTERY_RESULT, price_csv=DEMO_CSV
            ),
            response,
            share,
        )
        # 2. Lưu ra file JSON trong backend/data/audits/
        save_audit(result)
        # 3. Trả kết quả về cho frontend
        return result
    except UnknownPhoneModel as exc:
        raise HTTPException(404, str(exc)) from exc
    except PriceDataError as exc:
        raise HTTPException(500, "Dữ liệu giá demo không hợp lệ.") from exc


@app.post("/api/v1/audit/images", response_model=FinalAuditResponse)
def audit_images(
    response: Response,
    client_input: str = Form(..., description="Chuỗi JSON gồm 5 trường của ClientInput"),
    front: UploadFile = File(...), back: UploadFile = File(...),
    left: UploadFile = File(...), right: UploadFile = File(...),
    battery: UploadFile = File(...),
    share: bool = False,
    session: str | None = Header(None, alias="X-Device-Session"),
):
    """Replay chỉ nhận phone_01. Real gửi ảnh đến Gemini. Cả hai dùng bảng giá demo."""
    mode = os.getenv("AUDIT_MODE", "mock")
    response.headers["X-Audit-Mode"] = mode
    try:
        client = ClientInput.model_validate_json(client_input)
    except ValidationError as exc:
        raise HTTPException(422, "client_input sai JSON hoặc sai kiểu dữ liệu.") from exc
    if mode not in ("real","replay"):
        raise HTTPException(503,"Chọn chế độ replay hoặc real để kiểm tra ảnh.")
    client = device_session.bind(client, session, mode)
    try:
        # result = process_images(client, [front, back, left, right, battery], mode)
        # device_session.bind(client, session, mode)
        # return issue(result, response, share)
    # quang sửa
        result = process_images(client, [front, back, left, right, battery], mode)
        final_result = issue(result, response, share)
        save_audit(final_result)
        return final_result
    except UnknownPhoneModel as exc:
        raise HTTPException(404, str(exc)) from exc
    except PriceDataError as exc:
        raise HTTPException(500, "Kiểm tra cấu hình định giá demo.") from exc

app.add_api_route("/passport/{token}", passport, methods=["GET"], include_in_schema=False)

# quang thêm
@app.post("/api/v1/audit/validate-image")
def validate_single_image(
    slot: str = Form(..., pattern="^(front|back|left|right|battery)$"),
    file: UploadFile = File(...),
):
    from backend.ai_engine import validate_image

    with TemporaryDirectory(prefix="retech-check-") as tmp:
        path = save_image(file, slot, Path(tmp))
        result = validate_image(str(path))
    return {"slot": slot, **result}


@app.get("/api/v1/audits/{audit_id}", response_model=FinalAuditResponse)
def lookup_audit(audit_id: str):
    record = get_audit(audit_id.strip().upper())
    if record is None:
        raise HTTPException(404, "Không tìm thấy mã kiểm định.")
    return record