"""KHMT2 image adapter. Replay skips Gemini and can opt into live retail quotes."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException
from PIL import Image
from pydantic import ValidationError

from backend.services.vision_contract import accepted
from backend.schemas import AIExteriorResult, AIBatteryResult
from backend.services.pricing_engine import ROOT, price_source, load_phone_price, calculate_final_audit

SAMPLE = ROOT / "tests/sample_phones/phone_01"
FIELDS = ("front", "back", "left", "right", "battery")
LIMIT = 10 * 1024 * 1024


def save_image(upload, name, folder):
    source = upload.file
    source.seek(0)
    data = source.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise HTTPException(413, f"{name} vượt 10 MiB.")
    target = folder / (name + ".jpg")
    target.write_bytes(data)
    try:
        with Image.open(target, formats=["JPEG", "PNG"]) as im:
            if im.width * im.height > 20_000_000 or getattr(im, "n_frames", 1) != 1:
                raise HTTPException(413, f"{name} cần là ảnh tĩnh tối đa 20 MP.")
            im.load()
            fmt = im.format
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, f"{name} cần là ảnh JPEG hoặc PNG hợp lệ.") from exc
    if fmt == "PNG":
        target = target.rename(target.with_suffix(".png"))
    return target


def replay(paths):
    from backend.ai_engine import validate_image
    for name, path in zip(FIELDS, paths):
        if path.read_bytes() != (SAMPLE / (name + ".jpg")).read_bytes():
            raise HTTPException(422, f"Replay chỉ nhận đúng ảnh phone_01/{name}.jpg.")
    for path in paths[:4]:
        if not validate_image(str(path))["is_valid"]:
            raise HTTPException(422, f"OpenCV từ chối {path.stem}.")
    # Read the two JSON objects from the original KHMT1 console transcript.
    text = (SAMPLE / "KetQua.txt").read_text(encoding="utf-8-sig")
    decoder = json.JSONDecoder()
    exterior, end = decoder.raw_decode(text, text.index("{"))
    battery, _ = decoder.raw_decode(text, text.index("{", end))
    return {"exterior": exterior, "battery": battery}


def analyze(paths):
    from backend.ai_engine import analyze_phone_images
    try:
        return analyze_phone_images([str(p) for p in paths[:4]], [str(paths[4])])
    except Exception as exc:
        if isinstance(exc, ValueError) and str(exc).startswith("Ảnh không đạt chuẩn"):
            raise HTTPException(422, "Ảnh ngoại quan không đạt yêu cầu độ sáng hoặc độ nét.") from exc
        raise HTTPException(502, "AI không trả được kết quả. Kiểm tra key, model và hạn mức.") from exc


def process_images(client, uploads, mode, measurements=None, *, details=None):
    if mode not in ("real", "replay"):
        raise HTTPException(503, "Chọn AUDIT_MODE=replay hoặc real trên server.")
    if mode == "real" and not os.getenv("GEMINI_API_KEY", "").strip():
        raise HTTPException(503, "Chưa cấu hình GEMINI_API_KEY trên server.")
    path = price_source(mode)
    from backend.services import live_pricing
    live=live_pricing.enabled(mode)
    if not live:
        load_phone_price(client.phone_model, path)
    try:
        with TemporaryDirectory(prefix="retech-") as tmp:
            paths = [save_image(f, n, Path(tmp)) for f, n in zip(uploads, FIELDS)]
            # sửa để ảnh chụp màn hình được chấp nhận (quang)
            # if mode=="real":
            #     from backend.ai_engine import validate_image
            #     for image in paths:
            #         if not validate_image(str(image))["is_valid"]:
            #             raise HTTPException(422, f"Ảnh {image.stem} chưa đạt chất lượng.")
            if mode=="real":
                from backend.ai_engine import validate_image
                for image in paths:
                    if not validate_image(str(image), is_screenshot=(image.stem == "battery"))["is_valid"]:
                        raise HTTPException(422, f"Ảnh {image.stem} chưa đạt chất lượng.")
            result = replay(paths) if mode == "replay" else analyze(paths)
            raw = accepted(result)
            external = accepted(raw["exterior"])
            brand = external.pop("visual_brand", None)
            if brand is not None and not isinstance(brand, str):
                raise ValueError("Invalid visual brand")
            if mode == "real" and external.get("confidence") == 0:
                raise HTTPException(422, "Không xác nhận được ngoại quan máy. Vui lòng chụp lại.",
                                    headers={"X-Audit-Rejection":"image"})
            exterior = AIExteriorResult.model_validate(external)
            battery = AIBatteryResult.model_validate(accepted(raw["battery"]))
            if details is not None:
                details["vision"] = result
                details["vision_validity"] = {
                    part: {k: raw[part][k] for k in ("is_valid_phone_image","is_valid","error_reason","visual_brand") if k in raw[part]}
                    for part in ("exterior","battery")
                }
                details["visual_brand"] = brand
                if mode == "real" and measurements is not None:
                    from hashlib import sha256
                    details["_images"] = [sha256(p.read_bytes()).hexdigest() for p in paths[:4]]
    except (ImportError, OSError) as exc:
        raise HTTPException(503, "Kiểm tra thư viện, bộ ảnh mẫu và thư mục tạm.") from exc
    except (KeyError, TypeError, ValidationError, ValueError) as exc:
        raise HTTPException(502, "Dữ liệu AI hoặc KetQua.txt không đúng cấu trúc.") from exc
    return calculate_final_audit(client.model_dump(), exterior.model_dump(), battery.model_dump(),
                                 price_csv=path, source=mode, measurements=measurements, details=details,
                                 live_info=live_pricing.price(client.phone_model) if live else None)
