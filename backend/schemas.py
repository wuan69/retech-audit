"""Shared contract: never rename keys without team agreement."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

Grade = Literal["A", "B", "C"]
Percent = Annotated[StrictInt, Field(ge=0, le=100)]
Money = Annotated[StrictInt, Field(ge=0)]

class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

class ClientInput(ContractModel):
    phone_model: Annotated[StrictStr, Field(min_length=1, max_length=120)]
    screen_touch_ok: StrictBool
    screen_dead_pixel: StrictBool
    speaker_mic_ok: StrictBool
    gyro_gps_ok: StrictBool

class AIExteriorResult(ContractModel):
    grade: Grade
    defects: list[StrictStr]
    confidence: Annotated[float, Field(ge=0, le=1)]

class AIBatteryResult(ContractModel):
    battery_health_percent: Percent | None
    is_genuine_parts: StrictBool
    has_panic_full: StrictBool
    has_reset_counter: StrictBool
    raw_warning_text: StrictStr | None

class PriceDeduction(ContractModel):
    reason: StrictStr
    amount: Annotated[StrictInt, Field(lt=0)]

class RetailQuote(ContractModel):
    shop: StrictStr
    url: StrictStr
    at: StrictStr
    price: Money


class Valuation(ContractModel):
    median_vnd: Money
    ml_vnd: Money | None
    ml_percent: Percent
    note: StrictStr
    sources: list[RetailQuote]


class FinalAuditResponse(ContractModel):
    circular: dict | None = None
    valuation: Valuation | None = None
    audit_id: StrictStr
    phone_model: StrictStr
    original_market_price: Money
    suggested_price: Money
    price_deductions: list[PriceDeduction]
    overall_grade: Grade
    battery_health: Percent | None
    is_genuine_parts: StrictBool
    hardware_summary: StrictStr
    system_log_note: StrictStr | None
    co2_saved_kg: Annotated[float, Field(ge=0)] | None
    qr_code_base64: Annotated[StrictStr, Field(pattern=r"^data:image/png;base64,")]
    ai_advice: StrictStr
    # quang thêm
    exterior_defects: list[StrictStr] = Field(default_factory=list)
