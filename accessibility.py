"""Shared, validated accessibility preferences; no disability diagnoses."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math

from learning import JSONValue


@dataclass(frozen=True)
class AccessibilitySettings:
    text_scale: float = 1.0
    high_contrast: bool = False
    reduce_motion: bool = True
    simple_layout: bool = False
    readable_font: bool = True
    captions_enabled: bool = True
    narration_enabled: bool = False
    desktop_online_voice: bool = False
    speech_volume: float = 0.8
    speech_rate: float = 0.9

    def to_data(self) -> dict[str, JSONValue]:
        return dict(asdict(self))

    @classmethod
    def from_data(cls, data: JSONValue) -> AccessibilitySettings:
        if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid accessibility preferences")
        for key in ("high_contrast", "reduce_motion", "simple_layout", "readable_font",
                    "captions_enabled", "narration_enabled", "desktop_online_voice"):
            if type(data[key]) is not bool:
                raise ValueError(f"{key} must be on or off")
        numbers: dict[str, float] = {}
        for key, low, high in (("text_scale", 1.0, 2.0), ("speech_volume", 0.0, 1.0), ("speech_rate", 0.5, 1.5)):
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"{key} must be between {low} and {high}")
            numbers[key] = float(value)
        return cls(text_scale=numbers["text_scale"], high_contrast=data["high_contrast"] is True,
                   reduce_motion=data["reduce_motion"] is True, simple_layout=data["simple_layout"] is True,
                   readable_font=data["readable_font"] is True, captions_enabled=data["captions_enabled"] is True,
                   narration_enabled=data["narration_enabled"] is True,
                   desktop_online_voice=data["desktop_online_voice"] is True, speech_volume=numbers["speech_volume"],
                   speech_rate=numbers["speech_rate"])
