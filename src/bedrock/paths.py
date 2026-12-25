"""Operating-system-aware paths for application-owned writable data."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_cache_dir, user_config_dir, user_data_dir, user_log_dir


@dataclass(frozen=True, slots=True)
class AppPaths:
    config: Path
    data: Path
    cache: Path
    logs: Path

    @classmethod
    def for_app(cls, app_name: str, app_id: str) -> AppPaths:
        """Resolve standard per-user locations without creating them eagerly."""
        return cls(
            config=Path(user_config_dir(app_name, app_id)),
            data=Path(user_data_dir(app_name, app_id)),
            cache=Path(user_cache_dir(app_name, app_id)),
            logs=Path(user_log_dir(app_name, app_id)),
        )

    def ensure_writable_directories(self) -> None:
        """Create writable runtime directories when the application starts."""
        for path in (self.config, self.data, self.cache, self.logs):
            path.mkdir(parents=True, exist_ok=True)
