"""Short-lived device identity, owned by the backend. No OCR images kept."""
import os
from datetime import datetime, timezone, timedelta
from backend.services import local_store
from backend.services.vision_contract import accepted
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
from backend.services.pricing_engine import price_source, load_phone_price, UnknownPhoneModel, PriceDataError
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
    created_at: datetime
    identity: dict | None = None


def read_identity(path: Path):
    """Adapter for KHMT1 device OCR. No client-supplied fallback."""
    from backend import ai_engine
    reader = getattr(ai_engine, "audit_device_info", None)
    if not callable(reader):
        raise HTTPException(503, "Chưa tích hợp OCR thông tin thiết bị của KHMT1.")
    try:
        result = reader(str(path))
    except Exception as exc:
        raise HTTPException(502, "Không đọc được thông tin thiết bị. Hãy thử lại.") from exc
    return result


def resolve_identity(raw):
    raw = accepted(raw, "Ảnh thông tin thiết bị không hợp lệ. Hãy chụp lại.")
    try:
        info = Identity.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(422,"Cần đọc rõ tên kiểu máy và tổng dung lượng. Hãy chụp lại.") from exc
    name = " ".join(info.device_model.split())
    if not name or re.search(r"\d+\s*(GB|TB)\b",name,re.I):
        raise HTTPException(422,"Tên kiểu máy phải tách riêng dung lượng.")
    return f"{name} {info.storage_gb}GB"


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
    elif mode == "real":
        if info is None:
            raise HTTPException(422,"Cần ảnh Giới thiệu để khóa đúng dòng máy và dung lượng.")
        with TemporaryDirectory(prefix="retech-info-") as tmp:
            raw = read_identity(save_image(info,"info",Path(tmp)))
            model = resolve_identity(raw)
    else:
        raise HTTPException(503,"Chế độ kiểm định không khả dụng.")
    try:
        from backend.services import live_pricing
        canonical = (live_pricing.canonical(model) if live_pricing.enabled(mode)
                     else load_phone_price(model, price_source(mode))["phone_model"])
    except UnknownPhoneModel as exc:
        raise HTTPException(
            404,
            f"Đã nhận diện: {model} — nhưng chưa có giá trong bảng dữ liệu.",
        ) from exc
    except PriceDataError as exc:
        raise HTTPException(503,"Kiểm tra bảng giá.") from exc
    name, capacity = model.rsplit(" ", 1)
    identity = {"device_model": name, "storage_gb": int(capacity[:-2])}
    if mode == "real":
        identity.update({k: raw[k] for k in ("is_valid_phone_image","is_valid","error_reason") if k in raw})
    token = token_urlsafe(32)
    with _lock:
        now = monotonic()
        _purge(now)
        if previous in _sessions:
            local_store.revoke(previous)
            _sessions.pop(previous,None)
        if len(_sessions) >= MAX_SESSIONS:
            raise HTTPException(503,"Đã đầy phiên thử nghiệm. Vui lòng thử lại sau.")
        _sessions[token] = Session(canonical,mode,now+TTL,datetime.now(timezone.utc),identity)
    response.headers["Cache-Control"]="no-store"
    return {"session_id": token,"phone_model":canonical,"source":mode,
            "device_model": name, "storage_gb": identity["storage_gb"],
            "expires_in":TTL}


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
        if token in _sessions:
            local_store.revoke(token)
        _sessions.pop(token,None)


def persist(token, result, details, passport):
    if details.get("measurements") and details["mode"]=="real":
        from backend.services import resale
        details["_resale"]=resale.estimate(result,details)
    # A close/rotation cannot race the final session check and commit.
    with _lock:
        _purge(monotonic())
        s=_sessions.get(token)
        if not s or s.model!=result["phone_model"] or s.mode!=details["mode"]:
            raise HTTPException(401,"Phiên đã thay đổi hoặc hết hạn.")
        session=dict(token_hash=local_store.digest(token),mode=s.mode,
                     created_at=s.created_at.isoformat(),
                     expires_at=(s.created_at+timedelta(seconds=TTL)).isoformat())
        details["identity"] = s.identity
        after=None
        if details.get("measurements") is not None:
            from backend.services import circular
            after=circular.prepare(result,details,session["token_hash"])
        local_store.save_audit(result,details=details,session=session,passport=passport)
        if after:
            after()
