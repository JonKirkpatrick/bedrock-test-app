"""Runtime configuration for the desktop application."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field

from resume_builder.identity import ApplicationIdentity, load_identity

DEFAULT_WINDOW_WIDTH = 1280
DEFAULT_WINDOW_HEIGHT = 800
DEFAULT_STARTUP_TIMEOUT = 10.0
DEFAULT_SHUTDOWN_TIMEOUT = 5.0


@dataclass(frozen=True, slots=True)
class Settings:
    identity: ApplicationIdentity = field(default_factory=load_identity)
    debug: bool = False
    window_width: int = DEFAULT_WINDOW_WIDTH
    window_height: int = DEFAULT_WINDOW_HEIGHT
    startup_timeout_seconds: float = DEFAULT_STARTUP_TIMEOUT
    shutdown_timeout_seconds: float = DEFAULT_SHUTDOWN_TIMEOUT

    @property
    def app_name(self) -> str:
        return self.identity.name

    @property
    def app_id(self) -> str:
        return self.identity.app_id

    def __post_init__(self) -> None:
        """Validate invariants regardless of how settings are constructed."""
        if self.window_width <= 0:
            raise ValueError("window_width must be a positive integer")
        if self.window_height <= 0:
            raise ValueError("window_height must be a positive integer")
        if not math.isfinite(self.startup_timeout_seconds) or self.startup_timeout_seconds <= 0:
            raise ValueError("startup_timeout_seconds must be a positive finite number")
        if not math.isfinite(self.shutdown_timeout_seconds) or self.shutdown_timeout_seconds <= 0:
            raise ValueError("shutdown_timeout_seconds must be a positive finite number")

    @classmethod
    def from_environment(cls) -> Settings:
        """Load established identity and operational settings."""
        return cls(
            debug=os.getenv("BEDROCK_DEBUG", "").strip().lower() in {"1", "true", "yes"},
            window_width=_positive_int("BEDROCK_WINDOW_WIDTH", DEFAULT_WINDOW_WIDTH),
            window_height=_positive_int("BEDROCK_WINDOW_HEIGHT", DEFAULT_WINDOW_HEIGHT),
            startup_timeout_seconds=_positive_float(
                "BEDROCK_STARTUP_TIMEOUT", DEFAULT_STARTUP_TIMEOUT
            ),
            shutdown_timeout_seconds=_positive_float(
                "BEDROCK_SHUTDOWN_TIMEOUT", DEFAULT_SHUTDOWN_TIMEOUT
            ),
        )


def _positive_int(name: str, default: int) -> int:
    value = int(os.getenv(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _positive_float(name: str, default: float) -> float:
    value = float(os.getenv(name, default))
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number")
    return value
