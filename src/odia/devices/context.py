"""Validated device selections for a single runtime session."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from ..models.catalog import ModelSelection
from .environment import Environment

if TYPE_CHECKING:
    from .audio import AudioInput, AudioOutput
    from .camera import Camera


@dataclass(frozen=True)
class Context:
    """Keep configuration values separate from open streams and models."""

    environment: Environment
    camera: Camera
    audio_input: AudioInput | None = None
    audio_output: AudioOutput | None = None
    models: ModelSelection = field(default_factory=ModelSelection)
