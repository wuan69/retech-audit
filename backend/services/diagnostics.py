"""Classify browser measurements, not device attestations. No raw audio or location."""
from typing import Annotated, Literal
from pydantic import Field, model_validator
from backend.schemas import ContractModel, ClientInput

Unavailable = Literal["unsupported", "denied", "interrupted", "timeout"]
Ratio = Annotated[float, Field(ge=0, le=1)]
Angle = Annotated[float, Field(ge=0, le=180)]
Accuracy = Annotated[float, Field(ge=0, le=50_000_000)]


class Audio(ContractModel):
    # Fraction of microphone frames with signal, clipped sample ratio and
    # dB rise above ambient in the three played frequency bands.
    spread_db: Annotated[list[Annotated[float,Field(ge=0,le=300)]],Field(min_length=3,max_length=3)] | None = None
    harmonic_db: Annotated[list[Annotated[float,Field(ge=-300,le=300)]],Field(min_length=3,max_length=3)] | None = None
    active: Ratio
    clipped: Ratio
    tones: Annotated[list[Annotated[float,Field(ge=-160,le=160)]], Field(min_length=3,max_length=3)]


class Motion(ContractModel):
    gap_ms: int | None = Field(default=None,ge=0,le=600000)
    pitch: Angle
    roll: Angle
    samples: int = Field(ge=1,le=100000)


class Frame(ContractModel):
    focus_mode: Literal["continuous","single-shot","manual","none"] | None = None
    brightness: int = Field(ge=0,le=255)
    detail: int = Field(ge=0,le=1100000)


Frames = Annotated[list[Frame],Field(min_length=3,max_length=3)]
NAMES = dict(touch="Cảm ứng", display="Màn hình", mic="Mic", speaker="Loa",
             motion="Xoay", location="Định vị", rear="Camera sau", front="Camera trước")
LABELS = {"PASS":"Đạt phép đo","FAIL":"Báo lỗi","INCONCLUSIVE":"Chưa rõ",
          "UNSUPPORTED":"Không hỗ trợ","OBSERVED":"Quan sát"}


class Measurements(ContractModel):
    phone_model: str = Field(min_length=1,max_length=120)
    touch: Annotated[list[Annotated[int, Field(ge=0,le=59)]],Field(min_length=1,max_length=60)]
    max_contacts: int | None = Field(default=None,ge=0,le=32)
    age_months: int | None = Field(default=None,ge=0,le=240)
    platform_hint: Literal["iOS","Android","other"] | None = None
    colors: int = Field(ge=5,le=5)
    display: Literal["clear","issue","uncertain"]
    audio: Audio | Unavailable
    motion: Motion | Unavailable
    location: Annotated[list[Accuracy],Field(min_length=1,max_length=3)] | Unavailable
    rear: Frames | Unavailable
    front: Frames | Unavailable

    @model_validator(mode="after")
    def unique_cells(self):
        if len(set(self.touch)) != len(self.touch):
            raise ValueError("Trùng ô cảm ứng.")
        return self

    def statuses(self):
        def measured(value, ok):
            if value=="unsupported":
                return "UNSUPPORTED"
            return "PASS" if not isinstance(value,str) and ok(value) else "INCONCLUSIVE"

        def clear(frames):
            return sum(45<=f.brightness<=225 and f.detail>=75 for f in frames)>=2

        return {
            "touch":"PASS" if len(self.touch)==60 else "INCONCLUSIVE",
            "display":{"issue":"FAIL","clear":"OBSERVED","uncertain":"INCONCLUSIVE"}[self.display],
            "mic":measured(self.audio, lambda a:a.active>=0.1 and a.clipped<0.05),
            "speaker":measured(self.audio,lambda a:min(a.tones)>=10 and a.clipped<0.05),
            "motion":measured(self.motion,lambda m:m.samples>=3 and min(m.pitch,m.roll)>=15),
            "location":measured(self.location,lambda readings:len(readings)>=2 and sorted(readings)[1]<=100),
            "rear":measured(self.rear,clear), "front":measured(self.front,clear),
        }

    def pricing_flags(self):
        # Only confirmed issues are chargeable. Unknowns stay explicit in the
        # report and route to manual review, never converted to a passing test.
        states=self.statuses()
        return ClientInput(phone_model=self.phone_model,screen_touch_ok=states["touch"]!="FAIL",
                           screen_dead_pixel=states["display"]=="FAIL",
                           speaker_mic_ok="FAIL" not in (states["speaker"],states["mic"]),
                           gyro_gps_ok="FAIL" not in (states["motion"],states["location"]))

    def summary(self):
        states=self.statuses()
        parts=[f"{NAMES[k]}: {LABELS[v]}" for k,v in states.items()]
        parts[0]+=f" {len(self.touch)}/60"
        parts[1]+=" (tự xem 5 màu)"
        return "Đo qua trình duyệt · "+"; ".join(parts)

    def pending(self):
        return [NAMES[k] for k,v in self.statuses().items() if v in {"INCONCLUSIVE","UNSUPPORTED"}]
