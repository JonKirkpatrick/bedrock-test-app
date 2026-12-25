"""Shared metadata and entry-point support for native packaging."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDENTITY_RESOURCE = Path("resources/identity.toml")


@dataclass(frozen=True, slots=True)
class PackageConfig:
    root: Path
    name: str
    bundle_identifier: str
    description: str
    package: str
    executable: str
    version: str
    source_directory: Path


def load_config(root: Path = ROOT) -> PackageConfig:
    """Load and validate the established application coordinates."""
    root = root.resolve()
    identity_paths = list((root / "src").glob("*/resources/identity.toml"))
    if len(identity_paths) != 1:
        raise ValueError("Expected exactly one package-owned identity resource in src/")

    try:
        identity = tomllib.loads(identity_paths[0].read_text(encoding="utf-8"))
        application = identity["application"]
        python = identity["python"]
        project_data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        project = project_data["project"]
    except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
        raise ValueError(f"Application metadata is incomplete or invalid: {exc}") from exc

    package = python.get("package")
    executable = python.get("executable")
    if not isinstance(package, str) or not package.isidentifier():
        raise ValueError("Identity package must be a valid Python identifier")
    expected_identity = root / "src" / package / IDENTITY_RESOURCE
    if identity_paths[0].resolve() != expected_identity.resolve():
        raise ValueError("Identity package does not match the directory containing identity.toml")
    if not isinstance(executable, str) or not executable.strip():
        raise ValueError("Identity executable must be a non-empty string")
    scripts = project.get("scripts")
    expected_entry_point = f"{package}.desktop.launcher:main"
    if not isinstance(scripts, dict) or scripts.get(executable) != expected_entry_point:
        raise ValueError("Identity executable does not match the console entry point")
    distribution = python.get("distribution")
    if project.get("name") != distribution:
        raise ValueError("Identity distribution does not match pyproject.toml project.name")
    version = project.get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("pyproject.toml must define an application version")

    for key in ("name", "id", "description"):
        if not isinstance(application.get(key), str) or not application[key].strip():
            raise ValueError(f"Application identity field must be populated: {key}")
    if Path(application["name"]).name != application["name"]:
        raise ValueError("Application name must not contain path separators")

    return PackageConfig(
        root=root,
        name=application["name"],
        bundle_identifier=application["id"],
        description=application["description"],
        package=package,
        executable=executable,
        version=version,
        source_directory=root / "src",
    )


def render_entry(config: PackageConfig) -> str:
    """Render the generated console entry point used by PyInstaller."""
    return f"from {config.package}.desktop.launcher import main\n\nraise SystemExit(main())\n"
