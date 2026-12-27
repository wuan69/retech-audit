"""Normalize Quang's Vision validity fields at the provider boundary.

Client contracts and persisted SQL columns stay unchanged. Legacy fixtures
without validity fields remain supported; production Vision requires the new
boolean in its own schema.
"""
from fastapi import HTTPException


def accepted(data, fallback="Ảnh không hợp lệ. Vui lòng chụp lại."):
    if not isinstance(data, dict):
        raise HTTPException(502, "AI trả dữ liệu không đúng cấu trúc. Hãy thử lại.")
    flags = [data[k] for k in ("is_valid_phone_image", "is_valid") if k in data]
    reason = data.get("error_reason")
    if (any(type(flag) is not bool for flag in flags)
            or (flags and any(f != flags[0] for f in flags))
            or ("error_reason" in data and not flags)
            or (reason is not None and not isinstance(reason, str))
            or (flags and flags[0] and reason and reason.strip())):
        raise HTTPException(502, "AI trả trạng thái ảnh không nhất quán. Hãy thử lại.")
    if flags and flags[0] is False:
        # Render as plain text. Limit provider-generated text to a short reason.
        reason = " ".join((reason or "").split())[:250]
        raise HTTPException(422, reason or fallback, headers={"X-Audit-Rejection":"image"})
    return {k: v for k, v in data.items()
            if k not in ("is_valid_phone_image", "is_valid", "error_reason")}
