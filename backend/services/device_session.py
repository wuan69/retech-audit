"""Short-lived device identity, owned by the backend. No OCR images kept."""
import os
import re
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic

from fastapi import APIRouter, File, Header, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.services.image_audit import save_image
from backend.services.pricing_engine import DEMO_CSV, load_phone_price, UnknownPhoneModel, PriceDataError
from tests.contracts import MOCK_CLIENT_INPUT

router = APIRouter(prefix="/api/v1/device-session", tags=["Device session"])
TTL = 1800
MAX_SESSIONS = 256
_lock = Lock()
_sessions = OrderedDict()


class Identity(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    device_model: str = Field(min_length=1, max_length=108)
    storage_gb: int = Field(gt=0, le=16384)


@dataclass(frozen=True)
class Session:
    model: str
    mode: str
    expires: float


def read_identity(path: Path):
    """Adapter for KHMT1's future server-side function. No client-supplied fallback."""
    from backend import ai_engine
    reader = getattr(ai_engine, "audit_device_info", None)
    if not callable(reader):
        raise HTTPException(503, "Chưa tích hợp OCR thông tin thiết bị của KHMT1.")
    try:
        result = reader(str(path))
    except Exception as exc:
        # quang thêm
        print(">>> LOI OCR:", repr(exc))
        raise HTTPException(502, "Không đọc được thông tin thiết bị. Hãy thử lại.") from exc
    return result


# def resolve_identity(raw):
#     try:
#         info = Identity.model_validate(raw)
#     except ValidationError as exc:
#         raise HTTPException(422,"Cần đọc rõ tên kiểu máy và tổng dung lượng. Hãy chụp lại.") from exc
#     name = " ".join(info.device_model.split())
#     if not name or re.search(r"\d+\s*(GB|TB)\b",name,re.I):
#         raise HTTPException(422,"Tên kiểu máy phải tách riêng dung lượng.")
#     return f"{name} {info.storage_gb}GB"
# quang sửa theo nhàng
def resolve_identity(raw):
    if isinstance(raw, dict) and raw.get("is_valid_phone_image") is False:
        raise HTTPException(422, raw.get("error_reason") or "Ảnh không phải thông tin điện thoại hợp lệ. Hãy chụp lại.")
    if isinstance(raw, dict):
        raw = {"device_model": raw.get("device_model"), "storage_gb": raw.get("storage_gb")}
    try:
        info = Identity.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(422,"Cần đọc rõ tên kiểu máy và tổng dung lượng. Hãy chụp lại.") from exc
    name = " ".join(info.device_model.split())
    if not name or re.search(r"\d+\s*(GB|TB)\b",name,re.I):
        raise HTTPException(422,"Tên kiểu máy phải tách riêng dung lượng.")
    return f"{name} {info.storage_gb}GB", name, info.storage_gb

def _purge(now):
    while _sessions and next(iter(_sessions.values())).expires <= now:
        _sessions.popitem(last=False)


def ocr_ready():
    try:
        from backend import ai_engine
    except ImportError:
        return False
    return callable(getattr(ai_engine,"audit_device_info",None))


@router.post("")
def begin(response: Response, info: UploadFile | None = File(None),
        previous: str | None = Header(None, alias="X-Device-Session")):
    mode = os.getenv("AUDIT_MODE","mock")
    if mode in ("mock","replay"):
        if info is not None:
            raise HTTPException(422,"Chế độ mẫu không nhận ảnh thông tin thật.")
        model = MOCK_CLIENT_INPUT["phone_model"]
        device_model, storage_gb = model, None
    elif mode == "real":
        if info is None:
            raise HTTPException(422,"Thiếu ảnh Giới thiệu thiết bị.")
        with TemporaryDirectory(prefix="retech-info-") as tmp:
            model, device_model, storage_gb = resolve_identity(read_identity(save_image(info,"info",Path(tmp))))
    else:
        raise HTTPException(503,"Chế độ kiểm định không khả dụng.")
    try:
        canonical = load_phone_price(model, DEMO_CSV)["phone_model"]
    except UnknownPhoneModel as exc:
        raise HTTPException(
            404,
            f"Đã nhận diện: {model} — nhưng chưa có giá trong bảng dữ liệu.",
        ) from exc
    except PriceDataError as exc:
        raise HTTPException(503,"Kiểm tra bảng giá.") from exc
    token = token_urlsafe(32)
    with _lock:
        now = monotonic()
        _purge(now)
        if previous:
            _sessions.pop(previous,None)
        if len(_sessions) >= MAX_SESSIONS:
            raise HTTPException(503,"Đã đầy phiên thử nghiệm. Vui lòng thử lại sau.")
        _sessions[token] = Session(canonical,mode,now+TTL)
    response.headers["Cache-Control"]="no-store"
    # return {"session_id": token,"phone_model":canonical,"source":mode,
    #         "expires_in":TTL}
    return {
        "session_id": token,
        "phone_model": canonical,
        "device_model": device_model,
        "storage_gb": storage_gb,
        "source": mode,
        "expires_in": TTL,
        }


def bind(client, token, mode):
    if not token:
        raise HTTPException(401,"Cần bắt đầu phiên kiểm định.")
    with _lock:
        _purge(monotonic())
        session = _sessions.get(token)
    if session is None or session.mode != mode:
        raise HTTPException(401,"Phiên không hợp lệ hoặc đã hết hạn. Hãy tạo phiên mới.")
    if client.phone_model != session.model:
        raise HTTPException(409,"Dòng máy hoặc dung lượng khác phiên đã khóa.")
    return client.model_copy(update={"phone_model":session.model})


@router.delete("",status_code=204)
def close(token: str = Header(alias="X-Device-Session")):
    with _lock:
        _sessions.pop(token,None)
