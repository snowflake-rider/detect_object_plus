"""Construct runtime model managers from user-selected preset identifiers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .catalog import get_model_option

if TYPE_CHECKING:
    from ..speech.whisper import WhisperAudioManager
    from .yolo_world import YoloWorldDetector


def create_vision_manager(model_id: str) -> YoloWorldDetector:
    """Construct the vision manager selected by the setup context."""
    from .yolo_world import YoloWorldDetector

    option = get_model_option(model_id, kind="vision")

    if option.id == "yolo_world_v2_small":
        return YoloWorldDetector()

    raise ValueError(f"Unsupported vision model preset: {model_id}")


def create_voice_manager(
    model_id: str,
    *,
    device_id: int,
) -> WhisperAudioManager:
    """Construct the voice manager selected by the setup context."""
    from ..speech.whisper import WhisperAudioManager

    option = get_model_option(model_id, kind="voice")
    whisper_variants = {
        "whisper_base_ko": "base",
        "whisper_tiny_ko": "tiny",
    }

    try:
        whisper_model_name = whisper_variants[option.id]
    except KeyError as error:
        raise ValueError(f"Unsupported voice model preset: {model_id}") from error

    return WhisperAudioManager(
        device_id=device_id,
        model_name=whisper_model_name,
        sample_rate=16000,
        channels=1,
        block_size=1024,
        record_seconds=5,
        language="ko",
    )
