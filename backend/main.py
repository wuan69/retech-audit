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
from backend.services.local_store import get_audit, renew
# 
ROOT = Path(__file__).resolve().parents[1]
from dotenv import load_dotenv
from fastapi import File, Form, UploadFile
from pydantic import ValidationError
from backend.services.image_audit import process_images
from backend.services import device_session
from backend.services.diagnostics import Measurements
from backend.services.passports import issue, passport
load_dotenv(ROOT / ".env")
app = FastAPI(title="ReTech Audit | KHMT2 DEMO", version="4.2.0", description="Giá demo. JSON dùng mock. Ảnh dùng replay hoặc real theo cấu hình server.")
app.include_router(device_session.router)
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type","X-Device-Session"], expose_headers=["X-Audit-Mode","X-Passport-Path","X-Audit-Rejection"])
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
    from backend.services.live_pricing import enabled
    mode = os.getenv("AUDIT_MODE", "mock")
    return {"status": "ok", "audit_mode": mode,
            "live_ml": enabled(mode),
            "market": (mode=="real" and os.getenv("PRICE_SOURCE","market")=="market") or (mode=="replay" and os.getenv("REPLAY_MARKET")=="1"),
            "key_configured":bool(os.getenv("GEMINI_API_KEY","").strip()),
            "catalog": mode == "real" and os.getenv("PRICE_SOURCE") == "catalog",
            "device_ocr_ready": mode == "real" and device_session.ocr_ready()}

def finish(result,response,share,session,details):
    return issue(result,response,share,
                 commit=lambda final,p:device_session.persist(session,final,details,p))


@app.post("/api/v1/audit", response_model=FinalAuditResponse, response_model_exclude_unset=True)
def audit(data: ClientInput, response: Response, share: bool = False,
          session: str | None = Header(None, alias="X-Device-Session")):
    if os.getenv("AUDIT_MODE", "mock") != "mock":
        raise HTTPException(503, "Hãy dùng POST /api/v1/audit/images khi chạy replay hoặc real.")
    data = device_session.bind(data, session, "mock")
    response.headers["X-Audit-Mode"] = "mock"
    try:
        details={}
        result=calculate_final_audit(data.model_dump(),MOCK_AI_EXTERIOR_RESULT,
                                     MOCK_AI_BATTERY_RESULT,price_csv=DEMO_CSV,details=details)
        return finish(result,response,share,session,details)
    except UnknownPhoneModel as exc:
        raise HTTPException(404, str(exc)) from exc
    except PriceDataError as exc:
        raise HTTPException(500, "Dữ liệu giá demo không hợp lệ.") from exc


@app.post("/api/v1/audit/images", response_model=FinalAuditResponse, response_model_exclude_unset=True)
def audit_images(
    response: Response,
    client_input: str = Form(..., description="Chuỗi JSON gồm 5 trường của ClientInput"),
    front: UploadFile = File(...), back: UploadFile = File(...),
    left: UploadFile = File(...), right: UploadFile = File(...),
    battery: UploadFile = File(...),
    share: bool = False,
    session: str | None = Header(None, alias="X-Device-Session"),
):
    """Replay chỉ nhận phone_01. Real gửi ảnh đến Gemini. Kết quả phần cứng do người dùng tự khai."""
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
        details={}
        result=process_images(client,[front,back,left,right,battery],mode,details=details)
        return finish(result,response,share,session,details)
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
        # sửa trả về khi ảnh là chụp màn hình 
        # result = validate_image(str(path))
        # Chỉ bỏ qua check sáng/tối cho ảnh battery (chụp màn hình hoặc chụp lại qua máy thứ 2)
        result = validate_image(str(path), is_screenshot=(slot == "battery"))
    return {"slot": slot, **result}


@app.get("/api/v1/audits/{audit_id}", response_model=FinalAuditResponse, response_model_exclude_unset=True)
def lookup_audit(audit_id: str, response: Response):
    response.headers["Cache-Control"]="no-store"
    record = get_audit(audit_id.strip().upper())
    if record is None:
        raise HTTPException(404, "Không tìm thấy mã kiểm định.")
    return {**record, "system_log_note": None}

@app.post("/api/v1/audit/measured", response_model=FinalAuditResponse, response_model_exclude_unset=True)
def measured_audit(
    response: Response, measurements: str = Form(..., max_length=12000),
    front: UploadFile | None = File(None), back: UploadFile | None = File(None),
    left: UploadFile | None = File(None), right: UploadFile | None = File(None),
    battery: UploadFile | None = File(None), share: bool = False,
    session: str | None = Header(None, alias="X-Device-Session"),
):
    """Tính kết quả từ số đo trình duyệt. Không nhận cờ đạt/trượt do giao diện tự đặt."""
    try:
        report = Measurements.model_validate_json(measurements)
    except ValidationError as exc:
        raise HTTPException(422,"Số đo phần cứng thiếu hoặc sai định dạng.") from exc
    mode = os.getenv("AUDIT_MODE","mock")
    client = device_session.bind(report.pricing_flags(),session,mode)
    response.headers["X-Audit-Mode"]=mode
    details={}
    try:
        if mode=="mock":
            result=calculate_final_audit(client.model_dump(), MOCK_AI_EXTERIOR_RESULT,
                                         MOCK_AI_BATTERY_RESULT, measurements=report,details=details)
        else:
            uploads=[front,back,left,right,battery]
            if any(f is None for f in uploads):
                raise HTTPException(422,"Cần đủ 5 ảnh kiểm định.")
            result=process_images(client,uploads,mode,measurements=report,details=details)
        return finish(result,response,share,session,details)
    except UnknownPhoneModel as exc:
        raise HTTPException(404,str(exc)) from exc
    except PriceDataError as exc:
        raise HTTPException(503,"Cần kiểm tra bảng giá.") from exc


@app.get("/market",include_in_schema=False)
def market_page():
    return FileResponse(ROOT / "frontend/market.html")


@app.get("/api/v1/market")
def market_data():
    from backend.services.market import dashboard
    return dashboard()


@app.get("/api/v1/market/preview")
def preview_market(model: str, grade: str = "A"):
    """Illustrative exterior-only scenario. No audit record, session, QR or model lock."""
    from backend.services.pricing_engine import MARKET, load_phone_price, load_pricing_rules, RULES_PATH, _percent
    if grade not in ("A","B","C"):
        raise HTTPException(422,"Hạng ngoại quan không hợp lệ.")
    try:
        row=load_phone_price(model,MARKET)
        rules=load_pricing_rules(RULES_PATH)
    except UnknownPhoneModel as exc:
        raise HTTPException(404,str(exc)) from exc
    except PriceDataError as exc:
        raise HTTPException(503,"Kiểm tra cấu hình chi phí.") from exc
    base=row["market_price_vnd"]
    costs=rules["verified_model_costs_vnd"].get(row["phone_model"],{})
    amount=costs.get(grade,_percent(base,rules.get("grade_"+grade.lower()+"_pct",0)))
    return {"model":row["phone_model"],"grade":grade,"base":base,
            "deduction":min(amount,base),"estimate":max(0,base-amount)}


@app.get("/api/v1/references")
def references():
    from backend.services.evidence import references as get_data
    return get_data()

@app.post("/api/v1/audits/{audit_id}/passport",response_model=FinalAuditResponse, response_model_exclude_unset=True)
def renew_passport(audit_id: str,response: Response):
    """Reissue a temporary link without rerunning OCR or changing an audit."""
    record=lookup_audit(audit_id,response)
    if not os.getenv("PASSPORT_BASE_URL","").strip():
        raise HTTPException(409,"Máy chủ chưa cấu hình địa chỉ chia sẻ.")
    return issue(record,response,share=True,commit=lambda _,p:renew(record["audit_id"],p))


@app.get("/api/v1/market/history")
def market_history(model: str, days: int = 30):
    from backend.services import market as m, market_history as history
    if days not in (7, 30, 90, 365):
        raise HTTPException(422, "Chọn 7, 30, 90 hoặc 365 ngày")
    if model not in {r["model"] for r in m.targets()}:
        raise HTTPException(404, "Không có phiên bản này")
    return history.series(model, days)


@app.get("/api/v1/retail-observations")
def retail_observations():
    from backend.services.catalog4 import catalog
    return catalog()
