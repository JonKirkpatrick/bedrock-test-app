"""Authoritative, established application identity."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from resume_builder.runtime_resources import read_text


@dataclass(frozen=True, slots=True)
class ApplicationIdentity:
    name: str
    app_id: str
    description: str
    package: str
    distribution: str
    executable: str

    def __post_init__(self) -> None:
        for field_name in (
            "name",
            "app_id",
            "description",
            "package",
            "distribution",
            "executable",
        ):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"identity.{field_name} must be a non-empty string")
        if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", self.app_id):
            raise ValueError("identity.app_id must be a lowercase hyphen-separated identifier")
        if not re.fullmatch(r"[A-Za-z_]\w*", self.package):
            raise ValueError("identity.package must be a valid Python identifier")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", self.distribution):
            raise ValueError("identity.distribution contains unsupported characters")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", self.executable):
            raise ValueError("identity.executable contains unsupported characters")


def load_identity(path: Path | None = None) -> ApplicationIdentity:
    """Load the established application identity from its authoritative record."""
    try:
        content = read_text("identity.toml") if path is None else path.read_text(encoding="utf-8")
        raw = tomllib.loads(content)
        application = raw["application"]
        python = raw["python"]
        return ApplicationIdentity(
            name=application["name"],
            app_id=application["id"],
            description=application["description"],
            package=python["package"],
            distribution=python["distribution"],
            executable=python["executable"],
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"Established application identity is missing: {path}") from exc
    except (tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
        location = path or "packaged identity resource"
        raise ValueError(f"Invalid established application identity in {location}: {exc}") from exc
